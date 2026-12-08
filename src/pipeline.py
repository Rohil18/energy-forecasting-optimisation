"""raw -> validated -> curated with PySpark.   Run: python -m src.pipeline"""
import json
import logging
import sys
import time

import holidays
from pyspark.sql import SparkSession, functions as F

from src import config as C
from src.utils import last_sunday

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("pipeline")


def main():
    t0 = time.time()
    if not C.RAW_FILE.exists():
        raise FileNotFoundError(f"{C.RAW_FILE} not found. Run: python scripts/download_data.py "
                                "(or see README section 'Get the dataset').")
    spark = (SparkSession.builder.master("local[*]").appName("energy-pipeline")
             .config("spark.driver.memory", C.SPARK_MEM)
             .config("spark.sql.shuffle.partitions", "16")
             .config("spark.sql.session.timeZone", "UTC").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    C.CURATED.mkdir(parents=True, exist_ok=True); C.OUT_DIR.mkdir(parents=True, exist_ok=True)

    # ---------------- RAW (read-only) ----------------
    raw = spark.read.option("header", True).option("sep", ";").csv(str(C.RAW_FILE))
    ts_col, all_meters = raw.columns[0], raw.columns[1:]
    if len(all_meters) < 2:
        raise ValueError("Expected >=2 meter columns separated by ';' - wrong file or delimiter?")
    parsed = raw.withColumn("ts", F.to_timestamp(F.col(f"`{ts_col}`"), "yyyy-MM-dd HH:mm:ss"))
    n_raw = parsed.count()
    bad_ts = parsed.filter(F.col("ts").isNull()).count()
    if bad_ts / max(n_raw, 1) > 0.01:
        raise ValueError(f"{bad_ts}/{n_raw} timestamps failed to parse - check the file format.")
    wide = parsed.filter(F.col("ts") >= F.to_timestamp(F.lit(C.START_DATE))).cache()
    n_wide = wide.count()
    log.info("raw rows=%d, meters=%d, rows from %s=%d, bad timestamps=%d", n_raw, len(all_meters), C.START_DATE, n_wide, bad_ts)

    # ---------------- Meter selection (documented subset) ----------------
    num = lambda c: F.regexp_replace(F.col(f"`{c}`"), ",", ".").cast("double")
    active = wide.agg(*[F.sum(F.when(num(c) > 0, 1).otherwise(0)).alias(c) for c in all_meters]).collect()[0].asDict()
    ranked = sorted(all_meters, key=lambda c: (-(active[c] or 0), c))
    meters = [c for c in ranked if (active[c] or 0) >= C.MIN_ACTIVE_FRACTION * n_wide][:C.MAX_METERS]
    if not meters:
        raise ValueError("No meter satisfies MIN_ACTIVE_FRACTION; lower it or move START_DATE later.")
    log.info("selected %d/%d meters (active >= %.0f%% of rows)", len(meters), len(all_meters), 100 * C.MIN_ACTIVE_FRACTION)

    # ---------------- VALIDATE: wide -> long, parse numbers, quarantine ----------------
    stack = f"stack({len(meters)}, " + ", ".join(f"'{m}', `{m}`" for m in meters) + ") as (meter, kw_raw)"
    long = (wide.select("ts", F.expr(stack))
            .withColumn("kw", F.regexp_replace("kw_raw", ",", ".").cast("double")).drop("kw_raw"))
    first_active = long.filter(F.col("kw") > 0).groupBy("meter").agg(F.min("ts").alias("first_ts"))
    dst_days = [str(last_sunday(y, m)) for y in range(2010, 2017) for m in (3, 10)]
    start = F.expr("ts - interval 15 minutes")   # UCI stamps mark the END of the 15-min interval
    flagged = (long.join(F.broadcast(first_active), "meter", "left")
               .withColumn("reject_reason",
                           F.when(F.col("kw").isNull(), "missing_value")
                            .when(F.col("kw") < 0, "negative_value")
                            .when(F.to_date(start).cast("string").isin(dst_days) & (F.hour(start) == 1), "dst_ambiguous_hour")
                            .when(F.col("first_ts").isNull() | (F.col("ts") < F.col("first_ts")), "pre_activation_zero"))
               .cache())
    reasons = {r["reject_reason"]: r["count"] for r in flagged.filter("reject_reason is not null")
               .groupBy("reject_reason").count().collect()}
    flagged.filter("reject_reason is not null").select("meter", "ts", "kw", "reject_reason") \
        .write.mode("overwrite").parquet(str(C.CURATED / "quarantine"))
    valid = flagged.filter("reject_reason is null").select("meter", "ts", "kw")
    n_valid_pre = valid.count()
    valid = valid.dropDuplicates(["meter", "ts"])
    n_valid = valid.count()
    log.info("valid=%d duplicates=%d quarantined=%s", n_valid, n_valid_pre - n_valid, reasons)

    # ---------------- TRANSFORM (Spark workload) ----------------
    valid = valid.withColumn("kwh", F.col("kw") * C.INTERVAL_HOURS) \
                 .withColumn("istart", F.expr("ts - interval 15 minutes"))
    hourly = (valid.withColumn("hour", F.date_trunc("hour", "istart")).groupBy("meter", "hour")
              .agg(F.sum("kwh").alias("kwh"), F.max("kw").alias("peak_kw"), F.count("*").alias("n"))
              .filter(F.col("n") == C.INTERVALS_PER_HOUR).drop("n"))
    # weather join (hourly temperature) -- optional but recommended
    weather_used = C.WEATHER_FILE.exists()
    if weather_used:
        w = spark.read.option("header", True).csv(str(C.WEATHER_FILE)) \
            .select(F.to_timestamp("hour").alias("hour"), F.col("temp_c").cast("double").alias("temp_c"))
        hourly = hourly.join(F.broadcast(w), "hour", "left")
    else:
        log.warning("weather file missing (%s): modelling without temperature", C.WEATHER_FILE)
        hourly = hourly.withColumn("temp_c", F.lit(None).cast("double"))
    # calendar features: Portuguese public holidays + occupancy proxy (office hours on working days)
    hol = [str(d) for d in holidays.country_holidays("PT", years=range(2010, 2017)).keys()]
    hourly = (hourly.withColumn("date", F.to_date("hour"))
              .withColumn("is_holiday", F.col("date").cast("string").isin(hol).cast("int"))
              .withColumn("is_weekend", F.dayofweek("hour").isin(1, 7).cast("int"))
              .withColumn("occ_proxy", ((F.hour("hour").between(8, 17)) & (F.col("is_weekend") == 0)
                                        & (F.col("is_holiday") == 0)).cast("int")).drop("date"))
    hourly.write.mode("overwrite").parquet(str(C.CURATED / "hourly"))

    daily = (valid.withColumn("date", F.to_date("istart")).groupBy("meter", "date")
             .agg(F.sum("kwh").alias("kwh"), F.avg("kw").alias("avg_kw"), F.max("kw").alias("peak_kw"),
                  F.percentile_approx("kw", 0.10).alias("baseload_kw"), F.count("*").alias("n"))
             .filter(F.col("n") >= 90)
             .withColumn("load_factor", F.col("avg_kw") / F.col("peak_kw")))
    daily.write.mode("overwrite").parquet(str(C.CURATED / "daily"))
    (daily.groupBy("meter").agg(F.sum("kwh").alias("total_kwh"), F.max("peak_kw").alias("peak_kw"),
                                F.avg("load_factor").alias("avg_load_factor"), F.avg("baseload_kw").alias("avg_baseload_kw"),
                                F.avg("avg_kw").alias("avg_kw"))
     .write.mode("overwrite").parquet(str(C.CURATED / "meter_summary")))

    rng = hourly.agg(F.date_format(F.min("hour"), "yyyy-MM-dd HH:mm:ss"),
                 F.date_format(F.max("hour"), "yyyy-MM-dd HH:mm:ss")).collect()[0]
    report = {"generated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "raw_rows": n_raw, "bad_timestamps": bad_ts,
              "rows_in_window": n_wide, "start_date": C.START_DATE, "meters_in_file": len(all_meters),
              "meters_selected": meters, "valid_readings": n_valid, "duplicates_removed": n_valid_pre - n_valid,
              "quarantined_by_reason": reasons, "quarantined": int(sum(reasons.values())),
              "hourly_rows": hourly.count(), "daily_rows": daily.count(), "weather_used": weather_used,
              "hourly_range": [str(rng[0]), str(rng[1])], "runtime_s": round(time.time() - t0, 1),
              "timezone_note": C.TIMEZONE_NOTE}
    (C.OUT_DIR / "quality_report.json").write_text(json.dumps(report, indent=2))
    log.info("done in %.1fs: %s", time.time() - t0, {k: v for k, v in report.items() if k != "meters_selected"})
    spark.stop()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log.exception("Pipeline failed"); sys.exit(1)
