# Staging gate — private first, public only after green verdict

Sequence approved by the owner on 2026-12-28:

1. **Live connectors.** Pinecone, Box and Deepgram exercised against brand
   accounts, credentials only inside platform connectors/secrets, never in
   code, image, logs or evidence. Each connector shows its real role and
   one demonstrated fallback in the chained story.
2. **Private staging.** Deploy the synthetic demo to a private staging
   environment (Fly/Sprite), not public.
3. **Critical cases in staging.** Re-run P-20, P-23, P-31, P-40, P-51,
   P-55 and P-81 against the deployed environment, plus HTTP smoke of the
   demo endpoints.
4. **Sweeps.** Secret and identity sweep over the repository and the
   deployed staging demo. Synthetic data only, declared.
5. **Reviewer verdict.** Evidence package with SHA-512 hashes goes to the
   independent reviewer. Public deployment requires an explicit green
   verdict and the owner's word; silence is not approval.
6. **Public demo and submission.** Only after step 5.

## Evidence per connector

| Connector | Real role | Live check | Fallback shown |
| --- | --- | --- | --- |
| Pinecone | Cited retrieval for explanations | Query returns cited synthetic sources | Declared abstention; rules keep governing |
| Box | Source files and evidence export | Upload and read back an evidence file | Local copy; evidence marked pending upload |
| Deepgram | Voice in/out | Transcribe and synthesize a demo phrase | Complete text interface; voice never sole channel |

## Not yet executed

- Live connector accounts and endpoints are being created by the owner;
  no credentials exist in this repository or deployment config.
- Staging deployment waits for connector endpoints and the owner's
  deployment decision.
