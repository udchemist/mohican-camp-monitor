# Mohican campground site analysis

*Generated 2026-12-20 from ReserveOhio's live data and checked against the official ODNR campground map:
[mohicancampmap.pdf](https://dam.assets.ohio.gov/image/upload/ohiodnr.gov/documents/parks/parkmaps/mohicancampmap.pdf).
The machine-readable version is [data/sites.csv](../data/sites.csv).*

## Sources and how much to trust them

| Item | Source | Confidence |
|---|---|---|
| Site numbers and types (electric / full hookup) | ReserveOhio's live site list | **High**. Verified Dec 2026, and it matches the map legend: diamonds = full-service sites 27–64 and 133–145; open rectangles = electric. |
| Map position of every site | ReserveOhio's own map pin (latitude/longitude) for each site | **High** for relative position. Pins were placed by park staff, so absolute accuracy is probably ±10–20 m. Every site's numbered neighbours are 11–35 m away, which matches the printed map's layout. |
| Areas (A–H) | Drawn from the printed map's rows and loops | **High** for the area each site belongs to. Where areas begin and end is a judgment call; see the notes below. |
| "Adjacent" | Numbered next to each other (±1 or ±2) **and** pins ≤ 35 m apart | **High** when both agree. Sites close by pin but not by number (for example back-to-back across a road) are counted as *nearby*, not adjacent. |
| Walking distances | Straight-line between pins | **Approximate.** Roads, the river and slopes are not accounted for, so real walks can be longer. |

## Is the map current?

- The PDF's rules page matches current policy: reservations through reserveohio.com, 14 nights in any 30 days, 6 people per site.
- Its site types match ReserveOhio exactly.
- **Differences found:**
  - Sites **45, 47, 56, 105, 132** exist in ReserveOhio but **can't be booked online** (phone only or held). The monitor ignores them. 45 and 47 are on your exclusion list anyway.
  - There are no sites **107** or **109** in ReserveOhio; the numbering skips them.
  - The map says *"Non-electric Campsites 1–10"*. In ReserveOhio these are **T-1 … T-10** ("Tent Only"), and they are excluded.
  - ReserveOhio's "Mohican Campground 2" (sites **B-1 … B-23**) is the separate non-electric Class B campground. It is not monitored.
  - **Mohican-Memorial State Forest** camping is a different system entirely and is not on ReserveOhio.

## Areas

| Area | Sites | Type | Where on the map |
|---|---|---|---|
| A | 1–26 | Electric | Along the entrance road, next to the check-in station. Odd 1–23 are pull-through (excluded). |
| B | 27–44 | Full hookup | By the camp store. Odd 27–41 are pull-through on the north side of the road (excluded). |
| C | 45–64 | Full hookup | North-west row. Odd 45–59 are pull-through (excluded). |
| D | 65–86 | Electric | Riverside row along the Clear Fork. |
| E | 87–108 | Electric | South row of the big loop. It backs onto D and F. |
| F | 110–132 | Electric | Inner rows of the big loop. |
| G | 133–145 | Full hookup | West end. |
| H | 146–153 | Electric | West-end cul-de-sac. |

**Notes:**
- Area boundaries follow the printed map's rows. Some neighbouring areas touch: E–G is 15 m at sites 108↔134, and D–E is 22 m at 86↔87.
- Because of this, group closeness is mostly judged by **actual pin distances**, not just area labels.

## Site-by-site reference

"Adjacent" uses the rule above. "Nearest other sites" lists the two closest sites that are not adjacent.

### Area A: Entrance row (electric) (sites 1–26)

| Site | Type | Online? | Excluded? | Adjacent (high confidence) | Nearest other sites |
|---|---|---|---|---|---|
| 1 | Electric | yes | yes | 2, 3 | 4 (17 m), 6 (30 m) |
| 2 | Electric | yes |  | 1, 4 | 6 (45 m), 3 (46 m) |
| 3 | Electric | yes | yes | 1, 4, 5 | 6 (19 m), 8 (44 m) |
| 4 | Electric | yes |  | 2, 3, 6 | 1 (17 m), 5 (50 m) |
| 5 | Electric | yes | yes | 3, 6, 7 | 8 (23 m), 10 (39 m) |
| 6 | Electric | yes |  | 4, 5 | 3 (19 m), 1 (30 m) |
| 7 | Electric | yes | yes | 5, 8, 9 | 10 (22 m), 12 (32 m) |
| 8 | Electric | yes |  | 7, 9, 10 | 5 (23 m), 12 (31 m) |
| 9 | Electric | yes | yes | 7, 8, 10, 11 | 12 (22 m), 14 (28 m) |
| 10 | Electric | yes |  | 8, 9, 12 | 7 (22 m), 14 (28 m) |
| 11 | Electric | yes | yes | 9, 12, 13 | 14 (17 m), 16 (19 m) |
| 12 | Electric | yes |  | 10, 11, 14 | 9 (22 m), 16 (31 m) |
| 13 | Electric | yes | yes | 11, 14, 15 | 16 (15 m), 18 (22 m) |
| 14 | Electric | yes |  | 12, 13, 16 | 11 (17 m), 9 (28 m) |
| 15 | Electric | yes | yes | 13, 16, 17 | 18 (19 m), 20 (34 m) |
| 16 | Electric | yes |  | 14, 15, 18 | 13 (15 m), 11 (19 m) |
| 17 | Electric | yes | yes | 15, 19 | 20 (19 m), 22 (28 m) |
| 18 | Electric | yes |  | 16 | 15 (19 m), 13 (22 m) |
| 19 | Electric | yes | yes | 17, 20, 21 | 22 (17 m), 24 (26 m) |
| 20 | Electric | yes |  | 19, 22 | 17 (19 m), 15 (34 m) |
| 21 | Electric | yes | yes | 19, 22, 23 | 24 (17 m), 25 (22 m) |
| 22 | Electric | yes |  | 20, 21, 24 | 19 (17 m), 17 (28 m) |
| 23 | Electric | yes | yes | 21, 24, 25 | 26 (25 m), 19 (39 m) |
| 24 | Electric | yes |  | 22, 23, 25 | 21 (17 m), 19 (26 m) |
| 25 | Electric | yes | yes | 23, 24, 26 | 21 (22 m), 22 (37 m) |
| 26 | Electric | yes |  | 25 | 23 (25 m), 24 (36 m) |

### Area B: Full-service east (by camp store) (sites 27–44)

| Site | Type | Online? | Excluded? | Adjacent (high confidence) | Nearest other sites |
|---|---|---|---|---|---|
| 27 | Full hookup | yes | yes | 28, 29 | 30 (20 m), 32 (33 m) |
| 28 | Full hookup | yes |  | 27, 30 | 32 (42 m), 29 (44 m) |
| 29 | Full hookup | yes | yes | 27, 30, 31 | 32 (15 m), 34 (23 m) |
| 30 | Full hookup | yes |  | 28, 29, 32 | 27 (20 m), 34 (39 m) |
| 31 | Full hookup | yes | yes | 29, 32, 33 | 34 (19 m), 36 (20 m) |
| 32 | Full hookup | yes |  | 30, 31, 34 | 29 (15 m), 27 (33 m) |
| 33 | Full hookup | yes | yes | 31, 34, 35 | 36 (21 m), 38 (33 m) |
| 34 | Full hookup | yes |  | 32, 33, 36 | 31 (19 m), 29 (23 m) |
| 35 | Full hookup | yes | yes | 33, 37 | 38 (19 m), 40 (29 m) |
| 36 | Full hookup | yes |  | 34 | 31 (20 m), 33 (21 m) |
| 37 | Full hookup | yes | yes | 35, 38, 39 | 42 (19 m), 40 (21 m) |
| 38 | Full hookup | yes |  | 37, 40 | 35 (19 m), 33 (33 m) |
| 39 | Full hookup | yes | yes | 37, 41 | 43 (19 m), 42 (25 m) |
| 40 | Full hookup | yes |  | 38, 42 | 37 (21 m), 35 (29 m) |
| 41 | Full hookup | yes | yes | 39, 43 | 44 (24 m), 42 (42 m) |
| 42 | Full hookup | yes |  | 40, 43 | 37 (19 m), 39 (25 m) |
| 43 | Full hookup | yes |  | 41, 42, 44 | 39 (19 m), 37 (37 m) |
| 44 | Full hookup | yes |  | 43 | 41 (24 m), 39 (33 m) |

### Area C: Full-service west (sites 45–64)

| Site | Type | Online? | Excluded? | Adjacent (high confidence) | Nearest other sites |
|---|---|---|---|---|---|
| 45 | Full hookup | **phone only** | yes | 46, 47 | 48 (19 m), 50 (29 m) |
| 46 | Full hookup | yes |  | 45, 48 | 50 (45 m), 125 (48 m) |
| 47 | Full hookup | **phone only** | yes | 45, 48, 49 | 50 (17 m), 52 (26 m) |
| 48 | Full hookup | yes |  | 46, 47, 50 | 45 (19 m), 52 (40 m) |
| 49 | Full hookup | yes | yes | 47, 50, 51 | 52 (18 m), 54 (25 m) |
| 50 | Full hookup | yes |  | 48, 49, 52 | 47 (17 m), 45 (29 m) |
| 51 | Full hookup | yes | yes | 49, 52, 53 | 54 (18 m), 56 (27 m) |
| 52 | Full hookup | yes |  | 50, 51, 54 | 49 (18 m), 47 (26 m) |
| 53 | Full hookup | yes | yes | 51, 54, 55 | 56 (19 m), 58 (31 m) |
| 54 | Full hookup | yes |  | 52, 53, 56 | 51 (18 m), 49 (25 m) |
| 55 | Full hookup | yes | yes | 53, 56, 57 | 58 (19 m), 60 (29 m) |
| 56 | Full hookup | **phone only** |  | 54, 55, 58 | 53 (19 m), 51 (27 m) |
| 57 | Full hookup | yes | yes | 55, 58, 59 | 60 (22 m), 61 (32 m) |
| 58 | Full hookup | yes |  | 56, 57, 60 | 55 (19 m), 53 (31 m) |
| 59 | Full hookup | yes | yes | 57, 60, 61 | 62 (30 m), 55 (40 m) |
| 60 | Full hookup | yes |  | 58, 59, 61 | 57 (22 m), 55 (29 m) |
| 61 | Full hookup | yes |  | 59, 60, 62 | 57 (32 m), 58 (37 m) |
| 62 | Full hookup | yes |  | 61, 63 | 59 (30 m), 64 (38 m) |
| 63 | Full hookup | yes |  | 62, 64 | 61 (41 m), 59 (47 m) |
| 64 | Full hookup | yes |  | 63 | 62 (38 m), 142 (53 m) |

### Area D: Riverside row (sites 65–86)

| Site | Type | Online? | Excluded? | Adjacent (high confidence) | Nearest other sites |
|---|---|---|---|---|---|
| 65 | Electric | yes |  | 66, 67 | 70 (17 m), 71 (23 m) |
| 66 | Electric | yes |  | 65, 67 | 71 (21 m), 72 (25 m) |
| 67 | Electric | yes |  | 65, 66 | 72 (21 m), 73 (25 m) |
| 68 | Electric | yes |  | 69 | 65 (39 m), 70 (42 m) |
| 69 | Electric | yes |  | 68, 70 | 65 (25 m), 71 (36 m) |
| 70 | Electric | yes |  | 69, 71, 72 | 65 (17 m), 66 (26 m) |
| 71 | Electric | yes |  | 70, 72, 73 | 66 (21 m), 65 (23 m) |
| 72 | Electric | yes |  | 70, 71, 73 | 67 (21 m), 66 (25 m) |
| 73 | Electric | yes |  | 71, 72, 74 | 67 (25 m), 75 (37 m) |
| 74 | Electric | yes |  | 73, 75 | 76 (39 m), 72 (41 m) |
| 75 | Electric | yes |  | 74, 76 | 73 (37 m), 77 (45 m) |
| 76 | Electric | yes |  | 75, 77, 78 | 74 (39 m), 79 (55 m) |
| 77 | Electric | yes |  | 76, 78 | 79 (36 m), 75 (45 m) |
| 78 | Electric | yes |  | 76, 77, 79 | 80 (38 m), 81 (55 m) |
| 79 | Electric | yes |  | 78, 80 | 81 (35 m), 77 (36 m) |
| 80 | Electric | yes |  | 79, 81 | 78 (38 m), 82 (38 m) |
| 81 | Electric | yes |  | 80, 82 | 79 (35 m), 83 (40 m) |
| 82 | Electric | yes |  | 81, 83 | 80 (38 m), 84 (39 m) |
| 83 | Electric | yes |  | 82, 84 | 85 (39 m), 81 (40 m) |
| 84 | Electric | yes |  | 83, 85 | 82 (39 m), 81 (61 m) |
| 85 | Electric | yes |  | 84 | 83 (39 m), 86 (45 m) |
| 86 | Electric | yes |  | — | 87 (22 m), 88 (22 m) |

### Area E: Loop south row (sites 87–108)

| Site | Type | Online? | Excluded? | Adjacent (high confidence) | Nearest other sites |
|---|---|---|---|---|---|
| 87 | Electric | yes |  | 88, 89 | 86 (22 m), 91 (29 m) |
| 88 | Electric | yes |  | 87, 89, 90 | 86 (22 m), 91 (24 m) |
| 89 | Electric | yes |  | 87, 88, 90, 91 | 93 (26 m), 86 (27 m) |
| 90 | Electric | yes |  | 88, 89, 91, 92 | 93 (20 m), 95 (33 m) |
| 91 | Electric | yes |  | 89, 90, 92, 93 | 88 (24 m), 87 (29 m) |
| 92 | Electric | yes |  | 90, 91, 93, 94 | 95 (23 m), 88 (28 m) |
| 93 | Electric | yes |  | 91, 92, 94, 95 | 90 (20 m), 89 (26 m) |
| 94 | Electric | yes |  | 92, 93, 95, 96 | 97 (25 m), 90 (36 m) |
| 95 | Electric | yes |  | 93, 94, 96, 97 | 92 (23 m), 90 (33 m) |
| 96 | Electric | yes |  | 94, 95, 97, 98 | 99 (27 m), 101 (35 m) |
| 97 | Electric | yes |  | 95, 96, 98, 99 | 94 (25 m), 101 (34 m) |
| 98 | Electric | yes |  | 96, 97, 99, 100 | 101 (22 m), 94 (36 m) |
| 99 | Electric | yes |  | 97, 98, 100, 101 | 96 (27 m), 126 (35 m) |
| 100 | Electric | yes |  | 98, 99, 101, 102 | 103 (27 m), 96 (39 m) |
| 101 | Electric | yes |  | 99, 100, 103 | 98 (22 m), 126 (33 m) |
| 102 | Electric | yes |  | 100, 103, 104 | 101 (40 m), 98 (40 m) |
| 103 | Electric | yes |  | 101, 102, 104, 105 | 100 (27 m), 130 (30 m) |
| 104 | Electric | yes |  | 102, 103, 105, 106 | 100 (40 m), 108 (45 m) |
| 105 | Electric | **phone only** |  | 103, 104, 106 | 132 (22 m), 108 (27 m) |
| 106 | Electric | yes |  | 104, 105, 108 | 134 (35 m), 132 (39 m) |
| 108 | Electric | yes |  | 106 | 134 (15 m), 136 (24 m) |

### Area F: Loop inner rows (sites 110–132)

| Site | Type | Online? | Excluded? | Adjacent (high confidence) | Nearest other sites |
|---|---|---|---|---|---|
| 110 | Electric | yes |  | 111, 112 | 113 (27 m), 114 (34 m) |
| 111 | Electric | yes |  | 110, 112, 113 | 115 (39 m), 114 (40 m) |
| 112 | Electric | yes |  | 110, 111, 113, 114 | 115 (30 m), 116 (32 m) |
| 113 | Electric | yes |  | 111, 112, 114, 115 | 110 (27 m), 116 (38 m) |
| 114 | Electric | yes |  | 112, 113, 115, 116 | 118 (26 m), 117 (34 m) |
| 115 | Electric | yes |  | 113, 114, 116, 117 | 118 (28 m), 112 (30 m) |
| 116 | Electric | yes |  | 114, 115, 117, 118 | 120 (28 m), 112 (32 m) |
| 117 | Electric | yes |  | 115, 116, 118, 119 | 120 (26 m), 122 (33 m) |
| 118 | Electric | yes |  | 116, 117, 119, 120 | 114 (26 m), 122 (28 m) |
| 119 | Electric | yes |  | 117, 118, 120, 121 | 122 (22 m), 124 (29 m) |
| 120 | Electric | yes |  | 118, 119, 121, 122 | 124 (23 m), 117 (26 m) |
| 121 | Electric | yes |  | 119, 120, 122, 123 | 124 (19 m), 126 (30 m) |
| 122 | Electric | yes |  | 120, 121, 123, 124 | 119 (22 m), 126 (27 m) |
| 123 | Electric | yes |  | 121, 122, 124, 125 | 126 (19 m), 128 (29 m) |
| 124 | Electric | yes |  | 122, 123, 125, 126 | 121 (19 m), 120 (23 m) |
| 125 | Electric | yes |  | 123, 124, 126, 127 | 128 (17 m), 130 (30 m) |
| 126 | Electric | yes |  | 124, 125, 128 | 123 (19 m), 122 (27 m) |
| 127 | Electric | yes |  | 125, 128, 129 | 130 (17 m), 132 (32 m) |
| 128 | Electric | yes |  | 126, 127, 130 | 125 (17 m), 123 (29 m) |
| 129 | Electric | yes |  | 127, 130, 131 | 132 (21 m), 128 (40 m) |
| 130 | Electric | yes |  | 128, 129, 132 | 127 (17 m), 125 (30 m) |
| 131 | Electric | yes |  | 129, 132 | 133 (31 m), 134 (33 m) |
| 132 | Electric | **phone only** |  | 130, 131 | 129 (21 m), 105 (22 m) |

### Area G: West end full-service (sites 133–145)

| Site | Type | Online? | Excluded? | Adjacent (high confidence) | Nearest other sites |
|---|---|---|---|---|---|
| 133 | Full hookup | yes |  | 134, 135 | 136 (20 m), 131 (31 m) |
| 134 | Full hookup | yes |  | 133, 135, 136 | 108 (15 m), 138 (30 m) |
| 135 | Full hookup | yes |  | 133, 134, 136, 137 | 138 (23 m), 140 (37 m) |
| 136 | Full hookup | yes |  | 134, 135, 137, 138 | 133 (20 m), 108 (24 m) |
| 137 | Full hookup | yes |  | 135, 136, 138, 139 | 140 (22 m), 133 (36 m) |
| 138 | Full hookup | yes |  | 136, 137, 139, 140 | 135 (23 m), 134 (30 m) |
| 139 | Full hookup | yes |  | 137, 138, 140 | 141 (35 m), 147 (37 m) |
| 140 | Full hookup | yes |  | 138, 139 | 147 (22 m), 137 (22 m) |
| 141 | Full hookup | yes |  | 143 | 146 (31 m), 148 (32 m) |
| 142 | Full hookup | yes |  | 144 | 143 (36 m), 145 (42 m) |
| 143 | Full hookup | yes |  | 141, 144, 145 | 146 (34 m), 142 (36 m) |
| 144 | Full hookup | yes |  | 142, 143, 145 | 146 (42 m), 141 (50 m) |
| 145 | Full hookup | yes |  | 143, 144 | 146 (18 m), 148 (33 m) |

### Area H: West end electric (sites 146–153)

| Site | Type | Online? | Excluded? | Adjacent (high confidence) | Nearest other sites |
|---|---|---|---|---|---|
| 146 | Electric | yes |  | 148 | 145 (18 m), 141 (31 m) |
| 147 | Electric | yes |  | 149 | 140 (22 m), 150 (23 m) |
| 148 | Electric | yes |  | 146, 150 | 141 (32 m), 145 (33 m) |
| 149 | Electric | yes |  | 147, 150, 151 | 152 (25 m), 140 (33 m) |
| 150 | Electric | yes |  | 148, 149, 152 | 147 (23 m), 153 (40 m) |
| 151 | Electric | yes |  | 149 | 147 (33 m), 152 (36 m) |
| 152 | Electric | yes |  | 150, 153 | 149 (25 m), 147 (35 m) |
| 153 | Electric | yes |  | 152 | 149 (37 m), 151 (38 m) |

## Distance between areas (closest pair of sites, straight line)

| | A | B | C | D | E | F | G | H |
|---|---|---|---|---|---|---|---|---|
| **A** | — | 46 m | 430 m | 162 m | 362 m | 326 m | 533 m | 574 m |
| **B** | 46 m | — | 198 m | 160 m | 171 m | 114 m | 302 m | 347 m |
| **C** | 430 m | 198 m | — | 179 m | 88 m | 48 m | 53 m | 93 m |
| **D** | 162 m | 160 m | 179 m | — | 22 m | 63 m | 215 m | 233 m |
| **E** | 362 m | 171 m | 88 m | 22 m | — | 22 m | 15 m | 45 m |
| **F** | 326 m | 114 m | 48 m | 63 m | 22 m | — | 31 m | 82 m |
| **G** | 533 m | 302 m | 53 m | 215 m | 15 m | 31 m | — | 18 m |
| **H** | 574 m | 347 m | 93 m | 233 m | 45 m | 82 m | 18 m | — |
