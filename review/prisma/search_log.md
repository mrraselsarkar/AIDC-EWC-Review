
## arXiv API, 2026-12-08

- Query: `(abs:"data center" OR abs:"data centers" OR abs:"data centre" OR abs:"data centres" OR abs:datacenter OR abs:datacenters OR abs:datacentre OR abs:datacentres OR abs:hyperscale OR abs:"AI factory" OR abs:"AI factories" OR abs:"server farm" OR abs:"server farms") AND (abs:"machine learning" OR abs:"deep learning" OR abs:"reinforcement learning" OR abs:"foundation model" OR abs:"foundation models" OR abs:"large language model" OR abs:"large language models" OR abs:generative OR abs:agentic OR abs:"digital twin" OR abs:"digital twins" OR abs:"model predictive control" OR abs:"neural network" OR abs:"neural networks" OR abs:"surrogate model" OR abs:"surrogate models") AND (abs:energy OR abs:"power usage effectiveness" OR abs:water OR abs:"water usage effectiveness" OR abs:carbon OR abs:emission OR abs:emissions OR abs:"net-zero" OR abs:"net zero" OR abs:"life cycle") AND (cat:cs.DC OR cat:cs.LG OR cat:cs.AI OR cat:eess.SY) AND submittedDate:[201801010000 TO 202612082359]`
- Sorted by submission date; 384 hits reported, 384 unique records saved to `exports/arxiv_1.csv`.

## arXiv API, 2026-12-09

- Query: `(abs:"data center" OR abs:"data centers" OR abs:"data centre" OR abs:"data centres" OR abs:datacenter OR abs:datacenters OR abs:datacentre OR abs:datacentres OR abs:hyperscale OR abs:"AI factory" OR abs:"AI factories" OR abs:"server farm" OR abs:"server farms") AND (abs:"machine learning" OR abs:"deep learning" OR abs:"reinforcement learning" OR abs:"foundation model" OR abs:"foundation models" OR abs:"large language model" OR abs:"large language models" OR abs:generative OR abs:agentic OR abs:"digital twin" OR abs:"digital twins" OR abs:"model predictive control" OR abs:"neural network" OR abs:"neural networks" OR abs:"surrogate model" OR abs:"surrogate models") AND (abs:energy OR abs:"power usage effectiveness" OR abs:water OR abs:"water usage effectiveness" OR abs:carbon OR abs:emission OR abs:emissions OR abs:"net-zero" OR abs:"net zero" OR abs:"life cycle") AND (cat:cs.DC OR cat:cs.LG OR cat:cs.AI OR cat:eess.SY) AND submittedDate:[201801010000 TO 202612092359]`
- Sorted by submission date; 385 hits reported, 385 unique records saved to `exports/arxiv_1.csv`.

## OpenAlex, string 1, 2026-12-09

- API filter: `title_and_abstract.search:("data center" OR "data centers" OR "data centre" OR "data centres" OR datacenter OR datacenters OR datacentre OR datacentres OR hyperscale OR "AI factory" OR "AI factories" OR "server farm" OR "server farms") AND ("machine learning" OR "deep learning" OR "reinforcement learning" OR "foundation model" OR "foundation models" OR "large language model" OR "large language models" OR generative OR agentic OR "digital twin" OR "digital twins" OR "model predictive control" OR "neural network" OR "neural networks" OR "surrogate model" OR "surrogate models") AND (energy OR "power usage effectiveness" OR water OR "water usage effectiveness" OR carbon OR emission OR emissions OR "net-zero" OR "net zero" OR "life cycle"),from_publication_date:2018-01-01,language:en,type:article|review`
- 2093 hits reported, 2093 records saved to `exports/openalex_1.csv`.

## Semantic Scholar, string 1, 2026-12-09

- Bulk search query: `("data center" | "data centers" | "data centre" | "data centres" | datacenter | datacenters | datacentre | datacentres | hyperscale | "AI factory" | "AI factories" | "server farm" | "server farms") + ("machine learning" | "deep learning" | "reinforcement learning" | "foundation model" | "foundation models" | "large language model" | "large language models" | generative | agentic | "digital twin" | "digital twins" | "model predictive control" | "neural network" | "neural networks" | "surrogate model" | "surrogate models") + (energy | "power usage effectiveness" | water | "water usage effectiveness" | carbon | emission | emissions | "net-zero" | "net zero" | "life cycle")`; year 2018 on; no type filter (many records carry no type)
- 2818 hits reported, 2818 records saved to `exports/semscholar_1.csv`.

## OpenAlex, string 2, 2026-12-09

- API filter: `title_and_abstract.search:("data center" OR "data centers" OR "data centre" OR "data centres" OR datacenter OR datacenters OR datacentre OR datacentres OR hyperscale OR "AI factory" OR "AI factories" OR "server farm" OR "server farms") AND (energy OR "power usage effectiveness" OR water OR "water usage effectiveness" OR carbon OR emission OR emissions OR "net-zero" OR "net zero" OR "life cycle") AND (heatwave OR heatwaves OR "heat wave" OR "heat waves" OR "extreme heat" OR "climate extreme" OR "climate extremes" OR "compound event" OR "compound events" OR drought OR droughts OR "water stress" OR "water restriction" OR "water restrictions" OR "grid stress"),from_publication_date:2018-01-01,language:en,type:article|review`
- 126 hits reported, 126 records saved to `exports/openalex_2.csv`.

## Semantic Scholar, string 2, 2026-12-09

- Bulk search query: `("data center" | "data centers" | "data centre" | "data centres" | datacenter | datacenters | datacentre | datacentres | hyperscale | "AI factory" | "AI factories" | "server farm" | "server farms") + (energy | "power usage effectiveness" | water | "water usage effectiveness" | carbon | emission | emissions | "net-zero" | "net zero" | "life cycle") + (heatwave | heatwaves | "heat wave" | "heat waves" | "extreme heat" | "climate extreme" | "climate extremes" | "compound event" | "compound events" | drought | droughts | "water stress" | "water restriction" | "water restrictions" | "grid stress")`; year 2018 on; no type filter (many records carry no type)
- 97 hits reported, 97 records saved to `exports/semscholar_2.csv`.
