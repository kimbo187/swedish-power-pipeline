# Method

## Data

| Data | Source | Coverage |
| --- | --- | --- |
| Day-ahead price in SE4 | Bundesnetzagentur \| SMARD.de, through the Energy-Charts API | From 2023 |
| Nuclear, hydro, wind, solar and consumption in Sweden | Energy-Charts API | From 2023 |

Both are licensed under CC BY 4.0. The pipeline reads the licence in each response and stops if it changes. SE4 is used because its price has an open licence. The Swedish reactors are in SE3, so the link between nuclear output and the price in SE4 also depends on the transmission between the zones.

## From raw data to tables

- Prices are hourly until October 2025 and every 15 minutes after that. Everything is averaged to hours first, so both periods count the same.
- Days follow Swedish time. The day in March when the clocks change has 23 hours, and the one in October has 25.
- A day gets an average only if all its hours exist.
- On 27 October 2024, when the clocks changed, the source counts production twice for two hours. The data tests found it, because nuclear output was higher than the total capacity. Such hours are left out, so that day has no average.
- dbt tests check keys, plausible values, missing days and the share of incomplete days. If a test fails, the old report stays online.

## Nuclear output and price

Ordinary least squares on daily data. The price is explained by nuclear output, wind power and consumption, with one level per calendar month and per weekday. Standard errors allow for correlation between nearby days (Newey-West, 14 days).

Hydro power is left out on purpose. Hydro producers react to the price, so including it would hide part of the effect.

The result is an association. It can be affected by reactors that reduce output because prices are low, by maintenance that is planned for seasons with low demand, and by prices in neighbouring countries. A stronger study would use outages that nobody could plan for.

## Forecast

The price for a day is set at noon the day before. The forecast only uses prices up to the day before and production up to two days before, and a test checks this. It does not use weather forecasts, which professional forecasts do.

The methods are tested on the last 365 days. For each month, the models are trained on earlier days only. The two simple rules, "same as yesterday" and "same as a week ago", show whether a model is worth using at all.

## Limitations

- The report describes SE4 only.
- The data does not say why nuclear output falls. Planned and unplanned outages are not separated.
- GitHub pauses scheduled runs in repositories without activity for 60 days. The pipeline can then be started by hand.
