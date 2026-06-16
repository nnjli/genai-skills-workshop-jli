# Bonus Challenge 4 — Building Agents with AI Applications

**Goal:** Demonstrate the ability to use Google **AI Applications** (Conversational
Agents / Agent Builder) to create a no-code conversational agent that uses a
**Playbook** and a **Data Store** to answer user questions — grounding its answers in
your own documents instead of making things up.

Unlike the other challenges, this one is built in the **Google Cloud console UI**
rather than a Python notebook. The deliverable is the exported agent definition.

## Scenario

Build an agent for the fictional town of **Aurora Bay, Alaska**. The agent answers
frequently asked questions from citizens, tourists, and anyone else, using an FAQ
knowledge base, and declines questions unrelated to the town.

## Requirements (from the presentation)

1. Go to **AI Applications** in the Google Cloud console.
2. Create a **Conversational Agent** app called **Aurora Bay Agent** in `us-central1`.
3. Add an appropriate **goal** and **instructions** to the default Playbook.
4. Add a **Data Store** connected to the Cloud Storage bucket
   `gs://labs.roitraining.com/aurora-bay-faqs`.
5. **Test** the agent — confirm it answers from the data store and does not make things up.
6. **Export** the agent as JSON and submit it for grading.

## Files in this folder

| File | What it is |
| --- | --- |
| [`aurora-bay-agent-export.zip`](aurora-bay-agent-export.zip) | **The deliverable.** The Aurora Bay Agent exported from Ai Applications/Conversational Agents — the agent's full configuration (playbook, FAQ tool, data-store binding, settings) as a JSON bundle, uploaded for grading. |
| [`day-1-challenge-4-agent-builder-playbook.png`](day-1-challenge-4-agent-builder-playbook.png) | Screenshot of the **Agent Builder** editor showing the *Aurora Bay Agent Playbook* — its Goal, step-by-step Instructions, and the attached *Aurora Bay FAQ Tool* — alongside the live preview panel. |
| [`day-1-challenge-4-agent-chat-test.png`](day-1-challenge-4-agent-chat-test.png) | Screenshot of a **test conversation** with the published agent. It answers town questions (town hall location, public transit) from the data store and correctly refuses an off-topic question ("What is the capital of France?"). |
| [`day-1-challenge-4-faq-tool-config.png`](day-1-challenge-4-faq-tool-config.png) | Screenshot of the **Aurora Bay FAQ Tool** configuration — a *Data store* type tool, its description, and the connected *Aurora Bay FAQ Data Store* (unstructured documents). |
| [`day-1-challenge-4-faq-data-store-documents.png`](day-1-challenge-4-faq-data-store-documents.png) | Screenshot of the **Aurora Bay FAQ Data Store** detail page, listing the FAQ documents ingested from the `gs://labs.roitraining.com/aurora-bay-faqs` bucket. |

## Notes

- The agent is **grounded**: the playbook instructs it to answer *only* from the FAQ data
  store, which is why off-topic questions get a polite refusal (see the test conversation
  screenshot).
- This challenge is **UI-driven** (no `.ipynb`). The Cloud Storage source bucket is
  `gs://labs.roitraining.com/aurora-bay-faqs` and the app region is `us-central1`.
- The agent uses the **`gemini-2.5-flash`** model so it can run in the `us-central1`
  region required by the challenge.