# Independently annotated evaluation dataset

The repository contains schemas, not a real dataset. Collect approximately
20–50 meaningful consented cases, depending on course requirements and time.
Do not commit personal screenshots, raw recordings, log exports or API keys.

Recommended local structure (ignored by Git):

    evaluation/data/
      manifest.json
      sampling.json
      media/
        case-001.png
        case-002.png
      sequences/
        sequence-001/
          frame-000.png
          frame-001.png
    evaluation/results/
      detection.json
      judgments.csv
      interaction.csv

Copy manifest.example.json and sampling.example.json. Replace placeholders
with paths relative to each manifest; do not link outside its directory.
Record a dataset_id/version and data_origin. Keep a manifest and local
checksums of source media fixed for each experiment.

## Annotation procedure

1. Independently select normal and issue screens across programming tools,
   browsers, forms/configuration, and other external applications. Include
   ambiguous content (issue=null), not just easy positive cases.
2. Assign stable anonymized case IDs and application, error category
   (syntax, runtime, validation, environment, other, none, unknown), issue
   label (true/false/null), observable evidence and expected explanation.
3. Annotate normalized bounding region [left,top,right,bottom] in 0..1000
   when visible. For cursor tasks add screenshot-pixel pointer, question,
   expected answer and scoring notes. Do not expose answer labels to the
   model. Annotate each reviewer independently before model calls.
4. For memory/task transitions include only earlier observations and, if
   applicable, prior user questions/assistant answers; expected history
   references and outcome remain outside the model input. Separate same-app
   and different-app transitions. For recurrence/sampling use timestamped
   frames with independent half-open episode intervals.
5. For interaction, prewrite harmless expected action/outcome and approval
   condition; use interaction.template.csv and independent application
   state/log evidence. Mark the controlled demo distinctly from real
   external applications.
6. Review privacy, adjudicate labels, freeze the dataset, dry run to inspect
   request counts, and only execute with explicit approval for the cost.
   Preserve disagreement and unknowns. Publish anonymized aggregates, not
   raw private media.

Suggested coverage (adapt counts; not collected results): normal screens,
visible explicit errors, subtle or ambiguous states, cursor-pointed
questions, paired task-context transitions, return/recurrence sequences,
and safe approved interaction. Overlapping cases can serve multiple
paired experiments but do not inflate the independent sample count.
