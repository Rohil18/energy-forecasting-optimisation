# 3. Dataset card

## Primary dataset: ElectricityLoadDiagrams20112014 (UCI Machine Learning Repository)
- **Page:** https://archive.ics.uci.edu/dataset/321/electricityloaddiagrams20112014
- **Donor/citation:** Trindade, A. (2015). *ElectricityLoadDiagrams20112014* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C58C86
- **Licence:** Creative Commons Attribution 4.0 (CC BY 4.0), as listed on the UCI page. Attribution is given here and in the README.
- **Content:** electricity consumption of 370 Portuguese clients, 15-minute resolution, 2011-01-01 to 2014-12-31 (~140,256 rows x 370 columns).
- **File format:** `LD2011_2014.txt`, separator `;`, decimal comma, first column = timestamp (unnamed), other columns `MT_001`...`MT_370`.
- **Units:** kW per 15-minute interval. **kWh = kW / 4.**
- **Time zone:** Portuguese local time. UCI documents that on the March DST day values between 01:00 and 02:00 are zero for all meters, and on the October DST day that hour aggregates two hours. The pipeline excludes the 01:00 hour on both days.
- **Known issues handled:** meters created after 2011 hold zeros before they start (rows before the first non-zero reading are quarantined as `pre_activation_zero`); duplicates, missing and negative values are quarantined/removed.
- **Subset used (documented, configurable in `src/config.py`):** readings from 2013-01-01 (`START_DATE`); the 50 meters (`MAX_METERS`) with the most non-zero data, requiring >= 95% active rows (`MIN_ACTIVE_FRACTION`). Reason: laptop-friendly and avoids meters with long dormant periods.

## Data dictionary (curated hourly table)
| Field | Meaning |
|---|---|
| meter | client id `MT_xxx` |
| hour | hour start, local wall-clock time |
| kwh | energy in the hour (sum of four 15-min kWh); only complete hours kept |
| peak_kw | max 15-min kW in the hour |
| temp_c | hourly air temperature (Open-Meteo), same for all meters |
| is_holiday / is_weekend | Portuguese public holiday / Sat-Sun |
| occ_proxy | 1 for 08:00-17:59 on working days (calendar proxy, **not** measured occupancy) |

## Supporting data
- **Weather:** Open-Meteo Historical Weather API, `temperature_2m`, location assumed Lisbon (38.7223, -9.1393). https://open-meteo.com/en/docs/historical-weather-api (CC BY 4.0, free for non-commercial use).
- **Holidays:** Python `holidays` package (Portugal national calendar).
- **Tariff and emission factors:** see `config/assumptions.json` (ERSE tariff and APA factors, with URLs).

## Bias and limitations
- Clients are not necessarily buildings and their type/size/location are not disclosed; Lisbon weather is an assumption.
- No occupancy and no anomaly labels; anomaly evaluation uses injected spikes and is labelled simulated.
- Data ends 2014, so patterns (e.g., LED lighting, solar, remote work) may not represent current buildings.
- Portuguese-only, mixed commercial/industrial/residential clients: results do not generalise to other regions.
- Privacy: public, pseudonymous data; no personal data handled by the app.
