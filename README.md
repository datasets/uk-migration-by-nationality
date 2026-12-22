Net migration to the UK fell to a provisional 77,000 in the year to June 2026, down more than 90% from its peak of 944,000 in the year to March 2023. This dataset has immigration, emigration and net migration for British, EU and non-EU nationals since 2012, with reasons for coming, the largest nationalities, and an older series from 1964 to 2019.

## What stands out

- **Far fewer people are coming, and more leave than at the peak.** Between the peak and the year to June 2026, non-EU immigration fell from 1,170,000 to 550,000, and non-EU emigration rose from 122,000 to 292,000.
- **More British nationals leave than arrive.** The gap was 137,000 in the year to June 2026, and it has been negative in every period since 2012.
- **EU net migration turned negative in the year to June 2022 and has stayed there.** It peaked at 322,000 in the year to June 2016, the month of the Brexit referendum, and is now minus 45,000.
- **Work arrivals are down by more than two-thirds.** Non-EU immigration for work, including family members, went from 471,000 in 2023 to 135,000 in the year to June 2026.

## Data

- `data/net-migration.csv`: immigration, emigration and net migration for all, British, EU+ and non-EU+ nationals, for 12-month periods ending each quarter since June 2012.
- `data/by-reason.csv`: work, study, family, humanitarian and asylum, for non-EU+ nationals since 2019 and EU+ visa holders since 2021.
- `data/top-nationalities.csv`: the ten largest nationalities in each group in the year to June 2026, arriving and leaving, with their figures for the last five years.
- `data/uncertainty.csv`: ONS's 90% range around each estimate since June 2022.
- `data/legacy-1964-2019.csv`: the older series by citizenship, for calendar years.

A migrant here is someone who moves for at least 12 months. EU+ means the EU plus, from June 2021, Norway, Iceland, Liechtenstein and Switzerland.

## Caveats

- Periods ending in March 2025 or later are provisional and will change. ONS expects later revisions to put the latest net figure between 31,000 and 128,000 (90% range). The latest British figures are modelled and less certain than usual, because some source data was missing.
- Methods changed in June 2021. Treat any comparison across that date with care, and don't compare British figures from before and after; the `method` column marks the break.
- Periods overlap. For yearly figures, use only the rows ending in December.
- Don't join the older series to the current one. It relied mainly on a passenger survey (only on that survey before 1991) and gives net migration of 313,000 for 2019, where the current method gives 184,000.

## Source and licence

Office for National Statistics, [Long-term international immigration, emigration and net migration flows, provisional](https://www.ons.gov.uk/peoplepopulationandcommunity/populationandmigration/internationalmigration/datasets/longterminternationalimmigrationemigrationandnetmigrationflowsprovisional), released 26 November 2026, and [Long-term international migration 2.00, citizenship](https://www.ons.gov.uk/peoplepopulationandcommunity/populationandmigration/internationalmigration/datasets/longterminternationalmigration200citizenshipuk), released 26 November 2020. Licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/): free to use and share with credit to ONS.

## Upkeep

Updated every six months, when ONS publishes in May and November. A scheduled job checks twice a month, rebuilds the files with `scripts/build.py` and commits them if they pass a data check. The older series is finished and doesn't change.
