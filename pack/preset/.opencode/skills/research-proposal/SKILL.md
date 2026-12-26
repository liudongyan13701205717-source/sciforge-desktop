---
name: research-proposal
description: Use when writing a grant proposal, thesis proposal, or preregistration — from sprint plan to hypothesis registry to budget-ready timeline.
---

# Research Proposal Workflow

## 1. Sprint plan
- `research_sprint` (topic, corpus={lit_cards}, weeks=12) → brief + 4-phase schedule + action list
- `research_pipeline` (topic, corpus) for the lighter version

## 2. Hypotheses (make them falsifiable)
- `hypothesis_update` (hid="H1", statement="…") for each; status starts `proposed`
- `outline_compare` (outline, text) to confirm the proposal covers every planned section

## 3. Timeline
- `gantt_plan` (tasks=[…], start="2027-01-04") → week-level schedule with milestones

## 4. Preregistration-specific
- `research_templates` (id="preregistration") → required sections
- `claims_extractor` on the draft → every claim about "we will" must map to a planned analysis

## 5. Deadlines
- `deadline_add` (venue="NSFC 面上", deadline="2027-03-20") → `deadline_list` sorts by days left

## Rules
- A hypothesis without a stated test is a wish — pair each `hypothesis_update` with the experiment that could refute it.
- Keep the brief to one page; put details in the attached literature review (use the `literature-review` skill first).
