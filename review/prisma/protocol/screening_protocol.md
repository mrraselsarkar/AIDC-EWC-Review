# Screening protocol: review of AI for the energy, water and carbon of AI data centers under climate extremes

You screen bibliographic records for a review of artificial intelligence (AI) for the energy, water and carbon
of data centers, including the footprint of AI workloads and operation under climate extremes. Each record
shows an id, the year, the document type, the venue, the title and the abstract. About one record in eight has
no abstract; judge those from the title. Judge every record on its own and use nothing but the text of the
record. Abstracts longer than 1,500 characters are cut at 1,500 characters.

## Decision

**Include** a record when BOTH hold:

1. It reports a study: original research, a conference paper, a book chapter, a preprint, or a review or
   survey.
2. It concerns **data centers** and addresses their **energy, water or carbon**, with at least one of
   (a) to (c):
   - (a) it applies an **AI method**: machine learning of any kind (supervised, unsupervised, deep learning,
     neural networks, reinforcement learning), foundation models, large language models, generative models or
     AI agents, and digital twins, surrogate models or model predictive control that use learned models;
   - (b) it measures, estimates or models the **energy, water or carbon footprint of AI workloads** (training
     or inference runs, model lifecycles, AI clusters) or of AI data centers;
   - (c) it concerns **climate extremes or resource stress**: heatwaves, extreme heat or weather, drought,
     water stress or water restrictions, grid stress events, or climate change effects on operation.

   Data centers include cloud, colocation, hyperscale, enterprise and edge data centers, high-performance
   computing (HPC) facilities, server rooms and AI clusters, together with their cooling, power supply, waste
   heat and the scheduling or placement of their workloads (virtual machines, containers, jobs) when energy,
   water or carbon is a stated objective or result. Energy includes electricity, power, cooling energy, power
   usage effectiveness (PUE) and thermal management aimed at cooling or its energy. Carbon includes emissions,
   carbon intensity and carbon-aware operation.

   Classical optimization, metaheuristics (genetic algorithms, particle swarm, ant colony), fuzzy logic and
   rule-based control count as AI methods only when combined with a learned model.

**Exclude** otherwise, with ONE reason (take the first that applies):

- `not_study`: not a research paper or review. Examples: editorial, call for papers, proceedings front
  matter, a bare abstract with no study, a table of contents, a dataset or software description alone.
- `not_datacenter`: not about data centers in the sense above. Examples: buildings, factories, vehicles,
  power grids or microgrids without data centers; mobile, Internet of Things and edge devices, offloading
  between devices and base stations; wireless or optical networks; the design of chips, accelerators, memory
  or neural network models for efficient computing judged per operation or per device rather than at the
  level of a data center, cluster or AI workload; "data center" used solely as a source of data; carbon or
  water in another sense (carbon nanotubes, soil carbon, water quality).
- `no_resource`: about data centers, but none of energy, water or carbon is addressed. Examples:
  performance, latency or throughput alone, reliability, failure prediction, security, networking, storage,
  cost or pricing without a resource result.
- `no_ai`: about the energy, water or carbon of data centers, but with none of (a) to (c). Examples:
  heuristic or metaheuristic virtual machine consolidation, linear or integer programming, classical control,
  computational fluid dynamics of cooling alone, waste-heat reuse or liquid cooling designs, PUE statistics.

When the record is ambiguous but most likely meets both conditions, INCLUDE it.

## Coding of included records

- `kind`: `review` for a review, survey, tutorial, position paper or overview; otherwise `primary`.
- `family`: the main approach of the study (for a review, the one it mainly covers). Take the first that
  applies:
  - `genai`: foundation models, large language models, generative models (GAN, VAE, diffusion) or AI agents
    built on them;
  - `rl`: reinforcement learning, including deep and multi-agent reinforcement learning;
  - `mpc_twin`: model predictive control, digital twins or surrogate-based optimization that use learned models;
  - `ml`: other machine learning and deep learning (prediction, forecasting, classification, clustering,
    anomaly detection, learned scheduling), and reviews that cover several AI families evenly;
  - `footprint`: no AI method manages the facility; the study measures, estimates or models the energy, water
    or carbon of AI workloads or AI data centers (condition (b));
  - `extremes`: no AI method and no AI footprint; the study concerns condition (c) alone.
- `energy`, `water`, `carbon`: `true` when the record addresses that resource as an objective, a constraint
  or a reported result; otherwise `false`. At least one of the three is `true`.
- `extremes`: `true` when the record concerns condition (c), with or without AI; otherwise `false`.
- `validation`: for primary studies alone, the strongest setting in which results are reported:
  - `field`: measured in an operating data center, a production cluster or a cloud fleet;
  - `experiment`: simulation, emulation, testbed, laboratory or benchmark experiments, trace-driven
    evaluation, or a model with quantitative results;
  - `none`: conceptual, qualitative or a framework without quantitative results in the record.
  `null` for reviews.

## Output

For each part file, write ONE output file with one JSON object per line, in the order of the records, and
nothing else in the file. Exactly these keys:

{"id": "P0001", "decision": "include", "reason": null, "kind": "primary", "family": "rl", "energy": true, "water": false, "carbon": true, "extremes": false, "validation": "experiment", "note": ""}
{"id": "P0002", "decision": "exclude", "reason": "not_datacenter", "kind": null, "family": null, "energy": null, "water": null, "carbon": null, "extremes": null, "validation": null, "note": "accelerator design, energy per inference"}

- `reason` is null for includes; `kind`, `family`, `energy`, `water`, `carbon`, `extremes` and `validation`
  are null for excludes.
- `note`: empty for includes; for excludes at most ten words naming why.
- Every record of the part file must appear exactly once. Copy each id exactly as shown after "###".
