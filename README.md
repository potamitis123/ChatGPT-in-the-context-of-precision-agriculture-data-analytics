# ChatGPT in the context of precision agriculture data analytics

Code for the paper [ChatGPT in the context of precision agriculture data analytics](https://arxiv.org/abs/2311.06390) by Ilyas Potamitis. ChatGPT was asked 16 questions about hourly readings from a network of insect traps (counts, temperature, humidity and position), and wrote the code that answers them. This repository holds that code as one Python package, plus four questions that were MATLAB scripts (CQ10 to CQ13), five questions that support decisions in the field (CQ14 to CQ18) and a demo page with the answers for the summers of 2023 and 2024.

**[Open the demo page](https://potamitis123.github.io/ChatGPT-in-the-context-of-precision-agriculture-data-analytics/demo/)** in your browser, nothing to install.

The scripts exactly as ChatGPT wrote them are in commit [`bcf4fb8`](https://github.com/potamitis123/ChatGPT-in-the-context-of-precision-agriculture-data-analytics/tree/bcf4fb8).

[![A two-minute tour of the demo page: all 25 questions answered for the summer of 2023](demo/demo_2023.gif)](https://potamitis123.github.io/ChatGPT-in-the-context-of-precision-agriculture-data-analytics/demo/)

*A tour of the demo page with all 25 questions for the summer of 2023. More about it under [Demo page](#demo-page).*

## Install

Needs Python 3.11 or newer.

```
pip install -e .
```

This also installs the libraries that the package needs. [`requirements.txt`](requirements.txt) lists them, for installing the libraries alone.

## Answer the questions

The trap data is not in this repository. The code works with the readings of any year, see [Data from another year](#data-from-another-year).

```
trap-analytics list
trap-analytics answer collective_2023.csv Q1 CQ7
trap-analytics answer collective_2023.csv Q7 --save output
trap-analytics answer collective_2024.csv CQ4 --set trap=263
trap-analytics answer collective_2024.csv CQ14 --set level=10
trap-analytics answer collective_2024.csv CQ18 --other-season collective_2023.csv
```

`list` shows all questions. `answer` prints the answer and its tables, writes the plots to one HTML file per question in the folder `output` and opens it in the browser. With `--save` it writes to another folder and opens nothing. `--set` changes a parameter of a question, such as the trap that CQ4 looks at. CQ18 compares two seasons, so it needs a second file.

From Python:

```python
from trap_analytics.data import drop_filler, load_counts
from trap_analytics.questions import QUESTIONS

data, note = drop_filler(load_counts("collective_2024.csv"))
answer = QUESTIONS["CQ4"].answer(data, trap=263)
answer.text, answer.notes, answer.tables, answer.figures
```

## Data from another year

Put each season in its own CSV file with these columns and one row per trap and hour:

| Column | Holds |
|---|---|
| `Timestamp` | The full hour, such as `2025-06-01 21:00:00`, `01-Jun-2025 21:00:00` or `01/06/2025 21:00` (day first), in the time of Athens for every trap. See [Time zones](#time-zones). |
| `Counts` | Insects in that hour. Rows without a count are skipped. |
| `Temperature`, `Humidity` | °C and %, measured [inside the trap](#temperatures-inside-the-trap). Cells may be empty. |
| `Lat`, `Long` | Position in degrees. |
| `Name` | Number or name of the trap. |

Hours without data can simply be missing. A file that does not fit stops with a message that says what is wrong. Then all commands work as above, and this builds a demo page for any number of seasons:

```
trap-analytics demo collective_2024.csv collective_2025.csv --output demo_2025.html
```

Three things depend on the traps in the file:

- CQ4 and CQ5 name traps 213 and 217. Without them, the answers use the busiest trap and its nearest neighbour, and say so.
- CQ2, CQ10 and CQ16 are about Greece, CQ3 about Italy and CQ7 about Larissa. Without traps there, the page says that the question cannot be answered.
- CQ14 to CQ18 need complete nights from many traps, so they may have no answer early in a season.

### Time zones

All traps report to one account, which logs them in the time of Athens, wherever they stand. Insects follow the day where they are, so `load_counts` changes each trap's times to its local time. The CSV files stay as they are.

- The time zone of a trap is that of the nearest village or town, so new countries need no change in the code. Changes between summer and winter time are included.
- In 2023 this moves the 14 traps in Italy and the 11 in Spain back by one hour. Romania has the same time as Greece, so its 13 traps keep theirs.
- All questions use the local time, for example 21:00 to 04:59 as night. The column `Logged` keeps the time from the file.
- The hour that moves to the day before the file begins is left out: 25 readings with 50 insects in 2023.
- For a file from an account in another time zone, change `CLOCK` in [`data.py`](src/trap_analytics/data.py) or use `load_counts(path, clock="Europe/Madrid")`.

## Demo page

[Open it online](https://potamitis123.github.io/ChatGPT-in-the-context-of-precision-agriculture-data-analytics/demo/), or download `demo/index.html` and open it in a browser. Choose a question from the menu and switch between datasets. The page is one file; once downloaded, it needs neither a server nor the internet, also for the maps.

All plots are interactive. Hover over a chart for its values, drag across it to zoom in and double-click to zoom out. Maps move by dragging and zoom by scrolling. CQ11 and CQ12 rotate and CQ13 builds up night by night; the 3D charts need WebGL, which current browsers have. The camera button saves a plot as an image.

[`demo/datasets.toml`](demo/datasets.toml) lists the datasets, the readings that are left out and the traps that stand in for 213 and 217 in 2024. Such a file is only needed to leave out readings or to add notes. To rebuild the page:

```
trap-analytics demo demo/datasets.toml --data-dir <folder with the CSV files>
```

## Check these before using the results

Both datasets contain rows that look like filler: days on which a trap has no insects and exactly the same temperature from morning to night. The scripts that merged the logs of the traps filled hours without data with zero insects and the last known temperature and humidity. This filler makes up 20% of the 2023 readings and 34% of the 2024 readings, mostly in June. The commands `answer` and `ask` and the demo page leave them out. The original scripts kept them; add `--keep-filler` to do the same. `looks_like_filler` in [`data.py`](src/trap_analytics/data.py) decides which days they are. It works on whole days, so single filled hours stay in: 2% of the remaining readings in 2023 and 14% in 2024, there mostly on hot afternoons.

Without filler, the number of traps changes through the season: in 2024 about 40 ran on a day in June and 157 in August. Q5 therefore also compares the months over the traps that ran in all of them.

In 2024, three readings of 5,332, 1,640 and 1,032 insects at 17:00 on 1 June look like device errors. The demo page leaves them out and offers "2024 with errors" for comparison.

No 2024 temperature is above 40.0 °C, while 2023 has 33,978 readings above it. The script that merged the 2024 logs kept only 5 to 40 °C and filled the hours it dropped, so compare the heat in the two years with care.

### Temperatures inside the trap

The sensor sits in the shade inside the bucket of the funnel trap, and the sun heats the bucket. `Temperature` is therefore the air inside the trap. On sunny afternoons it is well above the air temperature that a weather station reports; at night the two are close.

In 2023 the readings go up to 57.8 °C, and 37 traps exceeded 50 °C at least once. These are not sensor faults, so they stay in the data. The hottest trap was 14 °C warmer than its neighbours within 15 km at 16:00, but within 1 °C of them at 04:00 and 20:00 on the same day.

Published measurements show the same effect:

- A beetle trap with a shaded sensor in a black bucket stayed at 45 to 49 °C around noon on a sunny day, and was only 1 to 3 °C warmer than the shade of a tree on a cloudy day: K. Nakamura, K. Soné and H. Ookuma (1999), [Modification of a commercial attraction trap for live trapping of Monochamus alternatus adults](https://doi.org/10.1303/jjaez.43.55).
- Temperature sensors in simple home-made sun shields read up to 7.4 °C too high by day, with negligible differences at night: J. M. Tarara and G.-A. Hoheisel (2007), [Low-cost shielding to minimize radiation errors of temperature sensors in the field](https://doi.org/10.21273/HORTSCI.42.6.1372).

For the questions this means:

- Q3, Q4 and CQ6 describe the climate inside the traps, not the weather.
- CQ8 is hardly affected, because it uses only the night.
- CQ16 adds up the warmth of the whole day, so its next generation comes some days too early. If the daytime readings are 5 °C above the air, a generation takes about 40 days instead of 36.

### Trap numbers and single-hour nights

Trap numbers are not the same traps in both years: of the 174 numbers that occur in both, only one is at the same place.

From 29 August 2024 on, nearly all insects of the whole network are logged in a single hour of the night, mostly at 00:00. CQ14 to CQ18 leave such nights out (`one_hour_nights` in `data.py`). The other questions still include them.

## Questions for decisions in the field

All traps catch the cotton bollworm (*Helicoverpa armigera*). About 90% stand in cotton and the rest in other crops; the data does not say which.

| Question | Helps to decide | What the data shows |
|---|---|---|
| CQ14 Action level | When to scout which field | 182 of 225 traps in 2023 and 134 of 165 in 2024 reached 7 moths on two nights in a row. In 2024 more than half of those did so as soon as their readings began, so their dates come too late. |
| CQ15 Early warning | Whether to scout now or wait | A high catch within five nights follows in 10-11% of the cases after three quiet nights, and in 95-96% after an average of 15 or more. |
| CQ16 Flight waves | When to expect the next wave | Shows the peaks per region. The forecast "one generation later" is no better than random dates: right for 2 of 7 peaks in 2024. |
| CQ17 Neighbours | How many traps to place | When one trap is on alert, another within 1 km is too in 55% (2023) and 70% (2024) of the cases. |
| CQ18 Hot spots | Where to place traps next season | Hot spots hardly repeat: rank correlation 0.13 between the years, against 0.49 and 0.34 between neighbours within one year. |

A night runs from 18:00 to 06:59 and counts only with at least 10 hours of readings. Two values come from the literature and are not confirmed for Greece:

- The action level of 7 moths per trap and night: G. V. P. Reddy and M. Manjunatha (2000), [Laboratory and field studies on the integrated pest management of Helicoverpa armigera in cotton, based on pheromone trap catch threshold level](https://repository.lsu.edu/entomology_pubs/1291/). The requirement of two nights in a row was added here.
- 605 day-degrees above 10.56 °C from one peak flight to the next: L. Coop (2018), [degree-day model of Oregon State University](https://instar.biossys.oregonstate.edu/wea/Helicoverpa_armigera_model.pdf). An independent [laboratory study](https://pps.agriculturejournals.cz/pdfs/pps/2006/04/05.pdf) found 625 day-degrees above 11.5 °C from egg to adult.

The data holds no crop damage, spraying, wind or rain. The answers say when and where to look, not whether spraying pays off.

## Maps and 3D charts

All plots of the questions use Plotly. The borders in `borders.json` come from [Natural Earth](https://www.naturalearthdata.com/), which is in the public domain. The maps show coasts, borders and cities, but no streets.

The nearest village or town in Q1 and CQ1 comes from `places.csv.gz`, a shortened copy of the cities500 list of [GeoNames](https://www.geonames.org/) under the [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) licence. It holds places with about 500 inhabitants or more. The search runs on your computer, so no trap position is sent anywhere.

CQ10 to CQ13 give the same totals as the MATLAB scripts, with three changes. CQ13 counts the hours after midnight with the evening before, where the script put them with the evening after. Its axes stay fixed while the season builds up. The colours of the 3D bars follow the cube root of the height, so that low bars differ too.

## Recordings and devices

```
trap-analytics audio samples/treevibe.mp3
```

This plots the waveform, power spectrum and spectrogram of a TreeVibes or wingbeat recording.

Readings, recordings and images of INSECTRONICS devices come from their API. Put your key in the environment variable `INSECTRONICS_API_KEY`, then:

```
trap-analytics measurements 861340049519018 --from 2023-02-16 --to 2023-02-20
trap-analytics files 868822041632066 --from 2023-06-15 --to 2023-11-10 --folder output/treevibes
```

| Device in the paper | ID | Command |
|---|---|---|
| E-funnel trap | 861340049519018 | `measurements` |
| TreeVibes | 868822041632066 | `measurements`, `files` (mp3) |
| Vision-based trap | 867280060721156 | `files` (jpg) |
| Wingbeat recorder | 565374519850399 | `files` (wav) |

[![Photo from inside an insect trap with a numbered box around each of 20 insects](samples/ICUIMG-f_20220610123705_0_marked.jpg)](samples/ICUIMG-f_20220610123705_0_marked.jpg)

*A photo from inside a trap with its 20 insects marked. Number 8, in orange, is mostly hidden behind the centre piece and less certain. Claude, an AI model, counted and marked them; the package has no command for this. The [photo without marks](samples/ICUIMG-f_20220610123705_0.jpg) is in `samples` too.*

## Ask a language model

```
pip install -e .[agent]
trap-analytics ask collective_2023.csv Q1 --allow-code-execution
```

This gives the question to a LangChain agent, which writes and runs its own pandas code. It needs an OpenAI key in `OPENAI_API_KEY`, and OpenAI charges for each request. The agent runs that code on your computer without a sandbox, which is why the flag is required.

## Where the results differ from the original scripts

On the 2023 data, and with `--keep-filler`, the package gives the same numbers as the original scripts, except here:

| Question | Original script | Now |
|---|---|---|
| All | Used the time of Athens for all traps. | Local time for the traps in Italy and Spain, see [Time zones](#time-zones). |
| Q2 | Cut every pair of traps to the length of the first pair, which dropped 14% of the readings (F = 75.2). It also tested whether pairs differ from each other, not whether neighbours do. | The ANOVA uses all readings (F = 147.9, or 173.0 without filler). A Wilcoxon test compares the two traps within each pair that ran together for at least 7 days. |
| Q3, Q4 | Q3 plotted five traps and Q4 correlated five, without a figure for the network. | Also compare all traps, leaving out those with less than a week of readings or a stuck temperature sensor. |
| Q6, CQ9 | Stopped with an error: a missing import, and data that was never loaded. | Run. |
| Q6 | Ranked every trap. | Leaves out traps with fewer than 7 days of readings. |
| Q7 | Matched hours to the wrong dates: 61 of the 92 days appeared and August was missing. | All 92 days, each from 21:00 to 21:00 so that no night is cut at midnight. |
| CQ3, CQ4 | Stopped with an error on current pandas versions. | Run. |
| CQ1, CQ2 | Folium maps, which load their code and background from the internet. | Plotly maps that work offline. The heat in CQ2 has a fixed reach of about 30 km. |
| CQ7 | Correlation at the same hour only, with missing hours counted as 0. | Also at shifts of up to 24 hours. Missing hours are left out, which changes the correlations by less than 0.001. |
| CQ8 | Averages over all hours, which mix the effect of heat with that of daylight. | Only the hours from 21:00 to 04:59, when these moths fly. |
| CQ9 | Three vertical axes in one plot. | Three plots, one above the other, from noon to noon so that the night stays whole. |

## Development

```
pip install -e .[dev]
pytest
ruff check .
```

## License

The code is under the [MIT license](LICENSE). It does not cover the trap data shown in the demo page and the GIF. The place names from GeoNames keep their own license, see [Maps and 3D charts](#maps-and-3d-charts).
