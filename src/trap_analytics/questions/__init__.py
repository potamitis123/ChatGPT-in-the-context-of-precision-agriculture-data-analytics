"""The questions. Q1 to CQ9 keep the wording that was put to ChatGPT."""

from collections.abc import Callable
from dataclasses import dataclass

from ..answer import Answer
from . import (
    cq1,
    cq2,
    cq3,
    cq4,
    cq5,
    cq6,
    cq7,
    cq8,
    cq9,
    cq10,
    cq11,
    cq12,
    cq13,
    cq14,
    cq15,
    cq16,
    cq17,
    cq18,
    q1,
    q2,
    q3,
    q4,
    q5,
    q6,
    q7,
)


@dataclass(frozen=True)
class Question:
    id: str
    title: str
    prompt: str
    answer: Callable[..., Answer]
    # Also needs the data of a second season, in the argument `other`.
    compares_seasons: bool = False


QUESTIONS = {
    question.id: question
    for question in [
        Question(
            "Q1",
            "Highest and lowest catches",
            "Which traps recorded the highest and lowest insect counts in an hour? In a day? "
            "What about in a week? Identify their location in each case",
            q1.answer,
        ),
        Question(
            "Q2",
            "Differences between neighbouring traps",
            "Is there a significant difference in insect counts between adjacent "
            "(<1 km distance) traps?",
            q2.answer,
        ),
        Question(
            "Q3",
            "Temperature across traps",
            "How does temperature vary across different traps? Pick five trap names at random "
            "and visualize this somehow and overlay a plot of min max values?",
            q3.answer,
        ),
        Question(
            "Q4",
            "Temperature against humidity",
            "Can you somehow quantify the correlation between temperature and humidity across "
            "all traps? Visualize for 2 traps.",
            q4.answer,
        ),
        Question(
            "Q5",
            "Trends over the season",
            "Are there any trends or patterns in insect counts over time?",
            q5.answer,
        ),
        Question(
            "Q6",
            "Average daily catch per trap",
            "What is the average daily count of insects for each trap? Visualize the first ten "
            "with the higher average value.",
            q6.answer,
        ),
        Question(
            "Q7",
            "Circadian rhythm",
            "What time are the insects most active (circadian rhythm). Show a heatmap of "
            "activity where the y-axis is the hours of the day and x-axis the days. "
            "Present a colorbar.",
            q7.answer,
        ),
        Question(
            "CQ1",
            "Trap locations on a map",
            "How many unique trap locations (Latitude, Longitude) are there? "
            "Can you show them on a world map?",
            cq1.answer,
        ),
        Question(
            "CQ2",
            "Catch heatmap of Greece",
            "How do counts vary with latitude and longitude in Greece only? Create a heatmap "
            "overlayed on a Greek map.",
            cq2.answer,
        ),
        Question(
            "CQ3",
            "Climate of busy Italian traps",
            "What is the average humidity and temperature and their standard deviation for the "
            "traps in Italy that captured weekly more than 100 insects in a week?",
            cq3.answer,
        ),
        Question(
            "CQ4",
            "Night-time outliers in one trap",
            "Create a list of events for the trap with ID 213 based on the timestamp between "
            "21.00pm and 4am and counts that you believe are outliers. Focus on outliers with "
            "high values. Each hour should be treated independently. Plot the timeseries and "
            "mark on it the outlier values.",
            cq4.answer,
        ),
        Question(
            "CQ5",
            "Do two traps catch alike?",
            "Determine whether the traps with IDs 213 and 217 have similar catch patterns.",
            cq5.answer,
        ),
        Question(
            "CQ6",
            "Humidity and temperature by hour",
            "Show a heatmap of Humidity and another one for temperature where the y-axis is the "
            "hours of the day and x-axis the timestamps. Visualize and present a colorbar that "
            "ranges from 0-100 for humidity and 0-60 for temperature.",
            cq6.answer,
        ),
        Question(
            "CQ7",
            "Traps closest to Larissa",
            "Find the closest three traps from the centre of the town Larissa. Perform "
            "crosscorrelation analysis on their counts.",
            cq7.answer,
        ),
        Question(
            "CQ8",
            "Temperature and humidity thresholds",
            "Is there a certain temperature and humidity threshold where the number of moths "
            "increases or decreases significantly?",
            cq8.answer,
        ),
        Question(
            "CQ9",
            "Peak hours and their climate",
            "Peak Activity: During which hours are the insects most active, and how does this "
            "relate to the prevailing temperature and humidity conditions?",
            cq9.answer,
        ),
        Question(
            "CQ10",
            "Catch per Greek region",
            "Which regions of Greece catch the most insects? Colour each region on a map by its "
            "total catch and mark the traps.",
            cq10.answer,
        ),
        Question(
            "CQ11",
            "Catch by temperature and humidity in 3D",
            "At which combinations of temperature and humidity are the most insects caught? Show "
            "it as a rotating 3D bar chart.",
            cq11.answer,
        ),
        Question(
            "CQ12",
            "Night-time catch by hour and temperature in 3D",
            "How does the catch shift between hours and temperatures during the night, from 18:00 "
            "to 06:00? Show it as a rotating 3D bar chart.",
            cq12.answer,
        ),
        Question(
            "CQ13",
            "The season, night by night in 3D",
            "How does the night-time catch develop over the season? Build it up night by night "
            "in 3D.",
            cq13.answer,
        ),
        Question(
            "CQ14",
            "Traps above the action level",
            "Which traps passed the action level of 7 moths per night on two nights in a row, and "
            "when did each of them first do so?",
            cq14.answer,
        ),
        Question(
            "CQ15",
            "Early warning of a high catch",
            "Do the last three nights warn of a high catch in the next five?",
            cq15.answer,
        ),
        Question(
            "CQ16",
            "Flight waves and the next one due",
            "When do the flight waves peak in each Greek region, and when is the next one due?",
            cq16.answer,
        ),
        Question(
            "CQ17",
            "Relying on a neighbour's trap",
            "Can a grower rely on a neighbour's trap, and how many traps does a region need?",
            cq17.answer,
        ),
        Question(
            "CQ18",
            "Hot spots from year to year",
            "Are the hot spots of one season the hot spots of the next?",
            cq18.answer,
            compares_seasons=True,
        ),
    ]
}
