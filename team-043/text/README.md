# Short English dialogue contrasts

This is a collection of newly written English prompts for inspecting a text router. It contains no recordings, personal records, original answer scripts or model files. The prompts use fictional situations. The collection is author-labelled and has not been independently validated.

## Files

- inputs.csv contains the previous topic or interaction state and the current utterance. Run one fresh interaction per row. Only these two fields are inputs.
- cases.csv adds the expected action, a semantic topic for answerable inputs, a short review note, an author review flag and grouping fields. Keep this file out of prediction. A bundle is only for comparing related rows after prediction.
- score.py checks a predictions CSV in input order. Run python score.py predictions.csv. The columns are action and topic. Use the topic names in cases.csv for answer and confirm. Leave topic empty for all other actions.

## Reading the labels

There are 179 situations with 145 distinct utterances. The initial 44 paraphrases and 17 follow-ups cover 61 topics. For each follow-up the same wording also occurs with no previous topic and with a different previous topic. These deliberately conservative labels ask for clarification before inferring a missing connection. Some utterances could support a different choice in an open conversation.

Another 42 pairs contrast similar questions, reversed meanings, refusal, negation, pausing, ambiguity, unsupported requests and omitted words. Omission fragments intentionally sound incomplete. Pair membership is not a feature.

- answer means the named topic is sufficiently clear for a candidate. Either answer or confirm with the right topic counts as a semantic hit. This does not authorize automatic playback.
- clarify means ask for a missing detail. A generic fallback avoids a wrong offer but does not count as targeted clarification.
- deny means acknowledge a denied state without assuming its opposite. decline means respect a refusal of advice or discussion.
- pause means interrupt ongoing speech. cancel means clear a pending request. Neither is satisfied by silence or a fallback.
- outside means decline an unsupported request. A generic recovery counts here.

The speaking and pending states describe the interaction before the utterance. No audio is needed. Inspect the wording before using this material. Report selection errors and missed topics separately from unwanted suggestions. These are development examples, not an independent benchmark or evidence of human speech accuracy.
