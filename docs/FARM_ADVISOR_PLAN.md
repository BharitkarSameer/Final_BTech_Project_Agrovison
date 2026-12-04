# KrishiDrishti farm advisor: one brief, built in phases

This joins two requests: the new My farm flow with a season roadmap, and the "Download My Farm Report" brief.

## What we are building

A farmer tells us the district, season and crop and marks the field on the map. KrishiDrishti then acts like an advisor for the whole season. It gives a week-by-week roadmap, follows the crop as it grows, corrects the roadmap when things change, and gives the farmer the whole plan as a report in English or Marathi.

The farmer should be able to answer:

- What should I grow, and on how much of my land?
- What do I do this week, and next week?
- How much water and fertiliser, and when?
- How much may I harvest and earn?
- What if the rain fails, or comes too much, or the price falls?
- I sowed a month ago. What now?

## Rules for every phase

1. **Nothing invented.** Every figure comes from a named source, a stated formula, or the farmer. If there is no source we say so.
2. **Each figure carries its kind:** measured, forecast, estimated, typed by the farmer, or not available.
3. **No promises** of yield or income. We give ranges.
4. **No pesticide names or doses.** For pests and disease we point to the leaf scan and the KVK.
5. **Only sensible plans.** Crops appear only in seasons and districts where official records show them. Soybean, for example, is a kharif crop here and is not offered for rabi.
6. **Ask once.** Every part uses what the farmer already entered. It stays on the farmer's phone.
7. **Keep what works.** The district pages, leaf scan, news, helper and the present My farm figures stay.
8. **English, Hindi and Marathi** on the site. English and Marathi in the report.

## The flow

1. Land: district, acres, season, water
2. Crop: the ranked list, as now
3. Field: mark it on the map (can be skipped)
4. Where are you now: not sown yet, or already growing
5. The plan: roadmap, this week, harvest and money, fertiliser, field from space, report

## Phases

Each phase is finished, tested and shown before the next one starts.

### Phase 1: New flow and season roadmap (built, December 2026)
- The flow above, with the map as its own step before the results
- A roadmap from land preparation to harvest, week by week: growth stage, jobs, dates, fertiliser in bags, water in mm and litres
- Water worked out with the FAO-56 daily water balance from crop, stage, soil, rain and evaporation, for flood, sprinkler or drip
- "Already growing": the plan starts from the sowing date, last watering and fertiliser given so far
- *Done when* it works for every sown crop we have stage data for, and says so for the others

### Phase 2: Follow the crop (built, December 2026)
- Tick jobs as done. Missed jobs move or are marked as too late
- A short weekly check: watered or not, rain at the farm, how the plants look, pests seen, flowering started
- The satellite reading of the field beside the farmer's answers
- The roadmap and the water balance change with the answers, with a line that says what changed and why
- *Done when* the same field with different answers gives different, explainable advice

### Phase 3: About this land (built, December 2026)
- Was the land green in each summer, monsoon and winter since 2018, beside the rain of that year, and the newest season against past ones. Not the crop's name: the satellite cannot tell it
- Monsoon rain and dry spells of the last 10 years, slope and the way it falls, river, lake or dam within 3 km
- Each source was first checked on real places in Maharashtra (`pipeline/check_land.py`, results in `data/product/land_check.json`)
- *Dropped:* soil type from the world soil map (an error of 5.3 against 4.7 for one guess everywhere, at 13 spots) and low spots inside a field (the height maps disagree). A two-minute hand test from FAO takes the place of the soil map

### Phase 4: Two crops together (built, December 2026)
- 20 pairs in mixed rows with their row ratio, from ICAR, MPKV and the state cotton package (`data/official/pairs.json`). A ratio advised for the farmer's area comes before one for the whole state
- Or any two crops of the season on separate parts. The farmer moves a slider. It starts at the split that did best in the worst 3 of the last 10 years of the district's record
- Money in an ordinary year, money in bad years and water, for each crop alone and for both together
- Both roadmaps on one timeline, with the weeks marked in which work or water meet, and a later sowing date where that helps
- The satellite map in two colours. If past years show weak patches, the line gives more of them to the crop that needs less water (our own rule, said so on the page)
- *Limits:* no district record exists for two crops grown together. In rows each crop is counted by its share of the rows, so a gain from growing them together is left out. The satellite can show where the field is weak, not which crop suits a corner

### Phase 5: Money, machines and risk (built, December 2026)
- Cost sheet by item, filled by the farmer, with published costs as a guide where they exist
- Income target: what area and yield it would need, and whether that is realistic
- Machines: rent or buy, in three levels. Prices only from a published source or the farmer
- "What if things do not go to plan": little rain, too much rain, late monsoon, heat and a price fall, from the district's own bad years and ICAR contingency plans

### Phase 6: Download My Farm Report (built, December 2026)
- A designed PDF in English or Marathi from the same figures as the page: cover, farm profile and map, crop advice, roadmap, water, fertiliser, money, risks, "Your next 5 steps", sources
- Same numbers in both languages. Proper Marathi text
- Every figure says what it is: told by the farmer, measured, forecast, official or estimated. Name, village and taluka are optional
- *Limits:* two crops together is not in the report. The maps are drawn from the district borders and the corners of the field, not from a satellite photo. Past crops of the land appear only after the page has read them that day. What an outside service does not answer is left out, with a note

### Phase 7: Check and write up (done, December 2026)
- Whole flow tested on laptop and phone width in three languages
- College report updated once

## What we cannot promise from the second brief

| Asked for | What we will do |
|---|---|
| Live mandi prices | The state board does not allow copies. The farmer types the price, or we add the data.gov.in service when the team has its own key |
| Future market price | Not predicted. Government price, the farmer's price, and "what if it falls by 20%" |
| Rain for the next 30 days | Forecast for 7 days. Beyond that we show what the last years brought |
| Soil moisture, NPK and pH from the map | Not measurable from space for one field. Soil Health Card, or marked as not available |
| Village and taluka on the report | Typed by the farmer |
| Equipment prices | Only with a source and date. Otherwise the farmer enters the local rent |
