# Chat benchmark (running backend)

API http://localhost:8080; 60 requests, 0 errors. Cells are median / p95 in ms (p95 only for 5 or more samples).

| group | n | understand | retrieval | llm (answer) | server total | wall clock | AI answers | fallback/guide | had evidence |
|---|---|---|---|---|---|---|---|---|---|
| ALL | 60 | - | 1 / 2 | - | 56 / 229 | 73 / 249 | 0/60 | 60/60 | 6/60 |
| category: cereals | 8 | - | 2 / 46 | - | 56 / 78 | 76 / 138 | 0/8 | 8/8 | 4/8 |
| category: pulses | 6 | - | 1 / 1 | - | 64 / 73 | 77 / 87 | 0/6 | 6/6 | 0/6 |
| category: oilseeds | 6 | - | 1 / 1 | - | 68 / 318 | 83 / 336 | 0/6 | 6/6 | 0/6 |
| category: cash | 8 | - | 1 / 20 | - | 65 / 133 | 85 / 148 | 0/8 | 8/8 | 2/8 |
| category: plantation | 10 | - | 1 / 1 | - | 48 / 463 | 61 / 477 | 0/10 | 10/10 | 0/10 |
| category: fruits | 10 | - | 1 / 1 | - | 76 / 264 | 98 / 283 | 0/10 | 10/10 | 0/10 |
| category: vegetables | 12 | - | 1 / 1 | - | 28 / 64 | 39 / 77 | 0/12 | 12/12 | 0/12 |
| language: en | 12 | - | 1 / 2 | - | 64 / 123 | 88 / 138 | 0/12 | 12/12 | 2/12 |
| language: hi | 12 | - | 1 / 2 | - | 63 / 126 | 76 / 139 | 0/12 | 12/12 | 2/12 |
| language: te | 10 | - | 1 / 20 | - | 64 / 208 | 77 / 230 | 0/10 | 10/10 | 2/10 |
| language: kn | 8 | - | 1 / 1 | - | 22 / 463 | 34 / 477 | 0/8 | 8/8 | 0/8 |
| language: ta | 10 | - | 1 / 1 | - | 62 / 229 | 78 / 249 | 0/10 | 10/10 | 0/10 |
| language: ml | 8 | - | 1 / 1 | - | 40 / 140 | 56 / 151 | 0/8 | 8/8 | 0/8 |
