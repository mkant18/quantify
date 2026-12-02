# Lane 14: Vendor retention and training terms (primary pages)
Researched: 2026-12-01. All access dates are 2026-12-01. About 27 fetches, vendor pages only. Not legal advice. Labels: **[P]** quoted from the vendor page; **[unverified]** page unreadable, missing the point, or not fetched; **[inference]** my reading; **[08]** taken from `docs/technical/08-model-and-vendor-options.md`, not re-read here.

Terms: "ZDR" is zero data retention, meaning the vendor writes no prompts or answers to disk. "Abuse monitoring" is the vendor logging or sampling inputs to catch misuse; it is the usual reason "zero retention" is not total.

## 1. Comparison table

| Vendor | (a) Default retention | (b) Trained on inputs by default? | (c) How ZDR is obtained | (d) Residency (Switzerland / EU) | (e) Deprecation notice and pinning |
|---|---|---|---|---|---|
| Anthropic API | 30 days | No | Agreement ("zero data retention agreement") | None found on pages read [unverified]; [08] says pricing page shows US-only option, no EU or Swiss switch | At least 60 days; pin dated IDs, but newer IDs (e.g. `claude-sonnet-5-5`) are undated and carry a "not sooner than" date |
| OpenAI API | Abuse logs up to 30 days | No | On request, "subject to prior approval" | Europe (EEA + Switzerland) offered, storage and processing | Page says "advance notice"; previews as short as 2 weeks; 6 months for GA per [08]; pinning not covered on page |
| Google Gemini API (paid) | "Limited period" for abuse logs, length not stated | No (paid); yes for free tier | Not stated on terms page [unverified] | Data "may be stored transiently or cached in any country"; no regional control stated | Not read [unverified] |
| Google Vertex AI | Abuse logs for Gemini ("may log"); cache up to 24 hours; up to 30 days for OpenAI-flagship models | No | Customer must act in several areas; some models cannot be ZDR | Regional endpoints stay in region; Zurich (`europe-west6`) is a Vertex region, but generative AI support there not confirmed; global endpoint serves anywhere | At least 45 days; page does not describe pinning |
| Azure OpenAI / Foundry | Abuse-monitoring sample stored in your geography; no day count on page | No | "Modified abuse monitoring" by application; being withdrawn for models released on or after 2026-11-01 | Standard deployments stay in chosen geography; DataZone EU may process in any EU member state; Switzerland not named on page | GA at least 60 days notice, 18-month lifecycle (12 for Anthropic and Mistral models); pin with `NoAutoUpgrade` |
| AWS Bedrock | Per model; set `none` for no retention where the model allows it | Not stated on pages read [unverified]; content "not shared with model providers" | Self-service setting `none` for most models; some models need retention; ZDR for those via AWS account manager | Zurich region [08, secondary]; EU cross-region profiles [unverified, page unreadable] | 6 months or 45 days "Legacy" period then EOL; dates on model card; pin by model ID |
| Mistral (La Plateforme) | Not stated in days; abuse monitoring excluded "when zero data retention has been activated" | Mistral may train as controller, customer can opt out; unclear for API | Activated on request [inference; page says only "activated"] | Page does not specify hosting; EEA is the "restricted country" test only | Deprecation and retirement dates in a table; no notice period stated; lifecycle policy page unread |
| Isaacus | "We do not retain Inputs and Outputs under normal operations" | No, unless you consent | Default behaviour, no application | Infrastructure mostly US plus Australia; Switzerland and EU not offered | Not found [unverified] |
| Voyage AI | Not stated; opt-out gives zero-day retention | Default not stated; opt-out stops training | Dashboard toggle, admin plus payment method; irreversible | Not covered on page [unverified] | Not found [unverified] |

## 2. Quoted evidence

### Anthropic API
- Retention: "we automatically delete inputs and outputs on our backend within 30 days of receipt or generation"; exception "When you and we have agreed otherwise (e.g. zero data retention agreement)" (https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data, 2026-12-01) [P].
- Training: "By default, we will not use your inputs or outputs from our commercial products ... to train our models." (https://privacy.claude.com/en/articles/7996868-is-my-data-used-for-model-training, 2026-12-01) [P]. Exception: feedback or opt-in.
- ZDR limits: "for Covered Models, we require limited data retention and review" and "Anthropic still retains User Safety classifier results" (https://privacy.claude.com/en/articles/8956058-i-have-a-zero-data-retention-agreement-with-anthropic-what-products-does-it-apply-to, via [08], not re-read).
- Deprecation: "For publicly released models, Anthropic gives at least 60 days' notice before retirement." Partner platforms "Claude Models on Google Cloud (Google managed) and Amazon Bedrock, set their own retirement schedules". Example: `claude-sonnet-5-5` "Not sooner than September 28, 2027"; `claude-opus-4-5-20251101` notified 2026-11-23, retires 2027-01-22, 60 days (https://platform.claude.com/docs/en/about-claude/model-deprecations, 2026-12-01) [P].

### OpenAI API
- Training and logs: "data sent to the OpenAI API is not used to train or improve OpenAI models"; "By default, abuse monitoring logs are generated for all API feature usage and retained for up to 30 days"; "Currently, these controls are subject to prior approval by OpenAI and acceptance of additional requirements." (https://developers.openai.com/api/docs/guides/your-data, 2026-12-01) [P].
- Residency: "Support by region" table lists "Europe (EEA + Switzerland)"; regional processing is available for Europe; storage at rest is "stored at rest in the selected region" (https://developers.openai.com/api/docs/guides/data-residency, 2026-12-01) [P].
- Deprecation: "We provide advance notice before retiring models so customers have time to plan and migrate." and "Preview models ... may be retired with much shorter notice, such as 2 weeks." (https://developers.openai.com/api/docs/deprecations, 2026-12-01) [P]. The 6-month GA figure and the 2026-11-18 EU-residency feature shutdown are from [08]; not re-quoted.

### Google Gemini API (paid and free)
- "Google doesn't use your prompts (including associated system instructions, cached content, and files" to improve products under Paid Services; "Google logs prompts and responses for a limited period of time, solely for detecting and preventing violations"; unpaid: "human reviewers may read, annotate, and process your API input and output"; residency: data "may be stored transiently or cached in any country in which Google or its agents maintain facilities"; Paid Services are required for API clients offered to users in "the EEA, Switzerland, or the UK" (https://aistudio.google.com/docs/terms, 2026-12-01) [P, quotes as returned by the fetch tool; the first quote is cut off mid-sentence].

### Google Vertex AI
- "Google won't use your data to train or fine-tune any AI/ML models without your prior permission or instruction."; "Google may log prompts to detect potential abuse"; cache "deleted no later than 24 hours after it's written"; "To achieve zero data retention, customers must take specific actions within each of these areas"; "When you use the global endpoint, requests and their cached data can be served from any region." (https://docs.cloud.google.com/vertex-ai/generative-ai/docs/data-governance, 2026-12-01) [P].
- Locations: lists "Zürich, Switzerland (`europe-west6`)"; "Google stores and processes your data only in the region that you specify for all features", excluding preview features; the page does not confirm generative AI models in Zurich (https://docs.cloud.google.com/vertex-ai/docs/general/locations, 2026-12-01) [P].
- Retirement: "we post a fixed date in the following table that gives you at least 45 days to migrate." Pinning not described (https://docs.cloud.google.com/vertex-ai/generative-ai/docs/learn/model-versions, 2026-12-01) [P].

### Azure OpenAI / Foundry
- "are NOT used to train any generative AI foundation models without your permission or instruction."; "Prompts and responses are processed within the customer-specified geography (unless you are using a Global or DataZone deployment type)"; "a sample of customer's prompts and completions may be selected for review"; "For models made available on or after November 1, 2026, Modified Abuse Monitoring will no longer be available, beginning on a future date to be announced." DataZone in the EU: "may be processed in that or any other European Union Member Nation." (https://learn.microsoft.com/en-us/azure/foundry/responsible-ai/openai/data-privacy, 2026-12-01) [P]. The page does not name Switzerland.
- Lifecycle: "GA model retirement notice | At least 60 days before retirement"; "Generally available models from Anthropic, DeepSeek, Fireworks, and Mistral AI follow a 12-month lifecycle instead of the standard 18-month lifecycle."; pin by `versionUpgradeOption` = `NoAutoUpgrade` ("deployment stops working at retirement"); "Retirement dates aren't extendable." (https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/model-retirements, 2026-12-01) [P].

### AWS Bedrock
- "Amazon Bedrock does not share your content with model providers for any current mode."; mode `none`: "Zero data retention. No request or response data is written to durable storage by AWS or shared with the model provider."; "If a model's `allowed_modes` includes `none`, we won't persist anything."; "If your organization requires zero data retention for compliance reasons and you need access to these models, contact your AWS account manager"; Claude Fable 5, 5.1 and 5.2 "retains all traffic for up to 30 days" and need `aws_review` unless the account is approved for ZDR (https://docs.aws.amazon.com/bedrock/latest/userguide/data-retention.html and https://docs.aws.amazon.com/bedrock/latest/userguide/abuse-detection.html, 2026-12-01) [P]. Both pages describe the setting as configured per Region and at account or project level. A no-training sentence was not in the text returned [unverified].
- Lifecycle: "There are two Legacy periods: 6 months and 45 days. Most models have a 6-month Legacy period."; "For Amazon Bedrock usage, only the dates on the model card apply." (https://docs.aws.amazon.com/bedrock/latest/userguide/model-lifecycle.html, 2026-12-01) [P]. Applies to models launched on or after 2026-09-07; older models follow a "Legacy" page not read.
- Residency: the EU cross-region page returned no content [unverified]; Zurich region facts are secondary, see [08].

### Mistral
- DPA: Mistral may be "Training its artificial intelligence models in accordance with its Privacy Policy" as controller (s. 2.3), with customer opt-out; abuse monitoring on the APIs is excluded "when zero data retention has been activated"; no hosting country stated (https://legal.mistral.ai/terms/data-processing-addendum, 2026-12-01) [P, as summarised by the fetch tool; I did not read the full text].
- Help centre: pay-as-you-go "Customers retain full control over this processing and have the right to opt out at any time." (https://help.mistral.ai/en/articles/347617-do-you-use-my-user-data-to-train-your-models, 2026-12-01) [P]; it does not mention the API explicitly.
- Models page: deprecated table gives deprecation then retirement dates (e.g. Codestral 25.08: Nov 30, 2026 then Dec 31, 2026, about one month); a "Model lifecycle policy" link was not readable (https://docs.mistral.ai/getting-started/models/models_overview/, 2026-12-01) [P]. The dedicated deprecation page returned 404.

### Isaacus
- "By default, we do not retain Inputs and Outputs under normal operations."; error exception "solely for the purpose of assisting us with identifying and resolving the cause of the error."; "We will not train our models on Inputs and Outputs except where you expressly consent to doing so"; "The vast majority of our critical infrastructure is located in the United States," with internal services in Australia (https://isaacus.com/privacy, 2026-12-01) [P]. Deprecation pages returned 404 [unverified].

### Voyage AI
- "customers can opt-out from Voyage storing and using their data for future model training."; opt-out gives "a zero-day retention of the data."; "you must have a payment method on file and be an organization Admin."; "You won't be able to opt-in again in the dashboard after you opt out." (https://docs.voyageai.com/docs/faq, 2026-12-01) [P]. Default not stated. Deprecation page returned 404 [unverified]; residency not on the page [unverified].

## 3. Which vendors give "zero retention and no training" for public documents with no special contract?

Test: works the day an account opens, by default or by a self-service setting, with no negotiated agreement or approval.

| Vendor | Meets the test? | Why |
|---|---|---|
| Isaacus | Yes, with a caveat | Not retained and not trained on by default. Caveat: error-debugging copies are allowed. Embedding and classifier models only; no general language model. |
| Voyage AI | Yes after one setting | Dashboard opt-out gives zero-day retention and no training. Needs an organization admin, a payment method, and cannot be undone in the dashboard. Default itself is not stated. |
| AWS Bedrock | Yes for models that allow `none`, after one setting | Self-service `none` mode; content not shared with model providers. Some newer models (Claude Fable 5.x) require 30-day retention unless AWS approves ZDR. No-training sentence not seen [unverified]. |
| Anthropic API | No | 30-day retention; ZDR needs an agreement. No training by default. |
| OpenAI API | No | Up to 30-day abuse logs; ZDR needs approval. No training by default. |
| Gemini API (paid) | No | Logs for "a limited period". No training on paid tier. |
| Vertex AI | No | Abuse logging for Gemini; ZDR needs specific actions and is not possible for some models. No training. |
| Azure OpenAI | No | Sampled abuse-monitoring store; opt-out is by application and is being withdrawn for new models. No training. |
| Mistral | No | Training allowed as controller unless the customer opts out; ZDR terms unclear. |

[inference] For a demo of public documents, retention is a low risk anyway; the three "yes" rows mean you can truthfully say "zero retention, no training" without calling a salesperson, but only for embeddings (Isaacus, Voyage) or for Bedrock models that allow `none`. For extraction with a first-party frontier model (Anthropic, OpenAI), the honest wording is "no training; 30-day safety retention" until an agreement is signed.

## 4. Unverified items that could change this table
1. Anthropic first-party Swiss or EU residency (not found on pages read).
2. Bedrock: a primary sentence on no training, which models allow `none`, and the EU profile destinations (Zurich).
3. Voyage default training and retention, and residency. Isaacus deprecation terms.
4. Mistral lifecycle policy and the Privacy Policy training default for API traffic.
5. Gemini API ZDR availability and the model-retirement policy.
6. Whether the Vertex and Azure Swiss regions host current frontier models.

## 5. Sources (all accessed 2026-12-01)
- https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data
- https://privacy.claude.com/en/articles/7996868-is-my-data-used-for-model-training
- https://platform.claude.com/docs/en/about-claude/model-deprecations
- https://developers.openai.com/api/docs/guides/your-data
- https://developers.openai.com/api/docs/guides/data-residency
- https://developers.openai.com/api/docs/deprecations
- https://aistudio.google.com/docs/terms
- https://docs.cloud.google.com/vertex-ai/generative-ai/docs/data-governance
- https://docs.cloud.google.com/vertex-ai/docs/general/locations
- https://docs.cloud.google.com/vertex-ai/generative-ai/docs/learn/model-versions
- https://learn.microsoft.com/en-us/azure/foundry/responsible-ai/openai/data-privacy
- https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/model-retirements
- https://docs.aws.amazon.com/bedrock/latest/userguide/data-retention.html
- https://docs.aws.amazon.com/bedrock/latest/userguide/abuse-detection.html
- https://docs.aws.amazon.com/bedrock/latest/userguide/data-protection.html
- https://docs.aws.amazon.com/bedrock/latest/userguide/model-lifecycle.html
- https://legal.mistral.ai/terms/data-processing-addendum
- https://help.mistral.ai/en/articles/347617-do-you-use-my-user-data-to-train-your-models
- https://docs.mistral.ai/getting-started/models/models_overview/
- https://isaacus.com/privacy
- https://docs.voyageai.com/docs/faq
