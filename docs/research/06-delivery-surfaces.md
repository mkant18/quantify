# Lane 6: Delivery surfaces (Word add-in, web, DMS, Google Docs, review tools)
Researched: 2026-12-01   Agent: Lane 6 research agent (Claude Haiku 5.5)

## Bottom line (3 to 6 sentences)
A Word add-in is technically feasible. Microsoft's Word JavaScript API can read and change paragraphs, ranges and content controls, and from WordApi 1.6 it can read, accept and reject tracked changes. For a demo, a task-pane add-in can be sideloaded for testing without a store listing or admin involvement, which Microsoft says is for testing only and not for production. Production distribution is either the public Microsoft Marketplace (which requires validation across every platform the add-in claims) or an admin-deployed "centralized deployment" or integrated apps portal, which depends on the firm's Microsoft 365 licences, Exchange Online and admin roles. Law firm IT approval is the least documented part: I found no published guidance on what a firm's security review checks, so that step needs direct conversations with firms. The DMS APIs (iManage, NetDocuments) are gated behind partner or developer registration, so they are a later integration, not a demo surface. My suggestion, for Michael to decide, is a sideloaded Word task pane for the demo, with a plain web view as a fallback.

## Findings

1. **The Word JavaScript API is an application-specific object model that runs in Word on the web, Windows (2016 or later), Mac and iPad.** It exposes objects such as body, paragraphs, content controls and inline pictures, and an add-in can insert, update, delete or move paragraphs. Add-in code runs in a browser-type environment and can be hosted on any web server stack. Source: https://learn.microsoft.com/en-us/office/dev/add-ins/word/word-add-ins-programming-overview (accessed 2026-12-01). Confidence: verified (primary Microsoft source, fetched).

2. **Word JavaScript calls are batched.** Commands queue and run only at `context.sync()`, so a clause-reading add-in needs to load properties and sync before reading them. Source: https://learn.microsoft.com/en-us/office/dev/add-ins/word/word-add-ins-programming-overview (accessed 2026-12-01). Confidence: verified (primary, fetched; the batching example is in the page's code sample).

3. **The shared Common API covers document metadata, settings and bindings, and the file itself.** The Common API can access document metadata and settings, bind to sections and capture events, and provides `getFileAsync` for downloading the open file. Source: https://learn.microsoft.com/en-us/office/dev/add-ins/word/word-add-ins-programming-overview (accessed 2026-12-01). Confidence: verified (primary, fetched). The `getFileAsync` mention came from a search summary, so check it against the Common API reference before relying on it.

4. **Tracked changes can be read and resolved from an add-in.** The `Word.TrackedChange` object (WordApi 1.6) exposes author, date, text and type, plus `accept()`, `reject()`, `getNext()` and `getRange()`. Body-level `getTrackedChanges()` returns a collection. Source: https://learn.microsoft.com/en-us/javascript/api/word/word.trackedchange (accessed 2026-12-01). Confidence: verified (primary Microsoft reference, fetched).

5. **Requirement sets determine what a client supports.** The current table lists WordApi 1.9 as supported on Office on the web (also on Windows 2411 and later, Mac 16.91 and iPad 16.91). WordApi 1.1 is the broadest floor. Desktop-only sets (WordApiDesktop 1.1 to 1.5) are not available on Office on the web. Add-ins should check the set at runtime and degrade gracefully. Source: https://learn.microsoft.com/en-us/javascript/api/requirement-sets/word/word-api-requirement-sets (accessed 2026-12-01). Confidence: verified (primary, fetched).

6. **Sideloading is for testing only.** Microsoft describes sideloading as a development-stage way to test on Windows, iPad, Mac or in a browser, and says it is "not for production". The procedure differs by platform and product. Source: https://learn.microsoft.com/en-us/office/dev/add-ins/publish/publish (accessed 2026-12-01) and https://learn.microsoft.com/en-us/office/dev/add-ins/testing/test-debug-office-add-ins (accessed 2026-12-01). Confidence: verified (two primary Microsoft pages, fetched).

7. **Three production distribution routes exist.** These are the Microsoft Marketplace (public, for distribution through the Office UI and a browser), the integrated apps portal in the Microsoft 365 admin center (for an organization's own users), and, for sovereign or government clouds or where the portal is unavailable, Centralized Deployment. Source: https://learn.microsoft.com/en-us/office/dev/add-ins/publish/publish (accessed 2026-12-01). Confidence: verified (primary, fetched).

8. **Marketplace validation requires the add-in to work on every platform its methods claim.** Section 1120.3 of the commercial marketplace certification policies is cited for this. An add-in that uses a Word API unavailable on a client (for example, Office on iPad) must either avoid that path or say so. Source: https://learn.microsoft.com/en-us/office/dev/add-ins/word/word-add-ins-programming-overview (accessed 2026-12-01) and https://learn.microsoft.com/en-us/office/dev/add-ins/publish/publish (accessed 2026-12-01). Confidence: verified (primary, fetched).

9. **Centralized Deployment needs an Exchange admin (or the Application Administrator role).** Users need a listed Microsoft 365 or Office 365 licence, Exchange Online mailboxes and OAuth-capable Exchange. It supports Word on Windows (1704 or later) and Mac (15.34 or later), and Office on the web. It does not support SharePoint deployment, Apps for Microsoft 365 SKUs without Exchange Online, or COM and VSTO add-ins. Changes can take up to 24 hours to reach users. Assignment works through Entra groups, but not nested groups. Source: https://learn.microsoft.com/en-us/microsoft-365/admin/manage/centralized-deployment-of-add-ins (accessed 2026-12-01). Confidence: verified (primary Microsoft 365 admin page, fetched).

10. **Permission and scope changes need the admin to consent again.** Updates that change requested permissions, scopes or events need fresh admin consent. Users stay on the existing version until then, and any manifest change needs a version bump. Source: https://learn.microsoft.com/en-us/office/dev/add-ins/publish/publish (accessed 2026-12-01). Confidence: verified (primary, fetched).

11. **Spellbook presents itself as working inside Word.** Its homepage says third-party paper can be "redlined against your playbook, right in Word", and lists the products Review, Associate, Repository and Autonomous Contract Management. Its law-firm solutions page did not state that it runs as a Word add-in, and it names only generic "integrations", not iManage or NetDocuments. The homepage redirects to spellbook.com. Sources: https://spellbook.com/ (accessed 2026-12-01) and https://spellbook.com/solutions-lp/law-firms (accessed 2026-12-01). Confidence: single-source (vendor's own pages, which disagree in emphasis).

12. **Harvey's public site describes a web platform plus connectors, not a named Word add-in.** It lists Vault, Spaces, Agents and Contract Intelligence, a Connector Library that links external tools through MCP, and regional app sites for the US, EU and AU. It names no Word add-in, no iManage or NetDocuments integration and no CLM integration. The page lists no pricing. Source: https://www.harvey.ai/ (accessed 2026-12-01). Confidence: single-source (vendor's own page; the summary was generated from the fetched page).

13. **Luminance's public site describes modules, not a named delivery surface.** It lists a negotiation module, a repository module, a workflows module (intake to signature, connecting to unnamed systems) and a search engine. It names no Word add-in and no DMS or CLM integration and states no pricing. Source: https://www.luminance.com/ (accessed 2026-12-01). Confidence: single-source (vendor's own page, fetched).

14. **At least four legal AI Word add-ins are listed on Microsoft's marketplace.** The search results included listings for Legistify CLM, OurFirm.ai, Qanooni AI and LEGALFLY. Their data-handling claims are vendor claims that I did not verify. Source: https://marketplace.microsoft.com/en-ca/product/wa200008933 (accessed 2026-12-01; listing seen in search results, not fetched). Confidence: unverified (listing names from search results only; I did not open the listings).

15. **Spellbook's own pages say it uses zero-data-retention agreements and that data is not used for training.** This came from a search summary of Spellbook marketing pages. Source: https://spellbook.com/ (accessed 2026-12-01, page-level claim not individually confirmed). Confidence: unverified.

16. **iManage's API is gated behind a customer or partner login.** The developer host (developer.imanage.com) did not resolve. Search summaries say the Work API reference is available to iManage customers and partners through the Help Center, that partner access goes through a technology partner programme, and that custom development must be registered as a client application. Sources: https://learn.microsoft.com/connectors/imanagework (accessed 2026-12-01, the connector page exists but I did not open it) and https://docs.imanage.com (accessed 2026-12-01, not opened). Confidence: single-source (search-summary claims; gating not confirmed from an official page).

17. **iManage endpoints are scoped by customer and library IDs.** Third-party guides show Work API v2 paths of the form `/work/api/v2/customers/{customerId}/libraries/{libraryId}/...`. Source: search summary of third-party integration guides (accessed 2026-12-01; not opened). Confidence: unverified.

18. **NetDocuments' developer access is not self-serve, and its API uses OAuth 2.0.** Third-party guides say access requires a support request for a developer portal account and that the API uses OAuth 2.0 with access tokens sent in an Authorization header. The guides disagree on the OAuth flow. Sources: https://nango.dev/docs/api-integrations/netdocuments.md (accessed 2026-12-01; search result only) and https://support.netdocuments.com/hc/en-us/articles/205219850 (accessed 2026-12-01, returned HTTP 401, so not read). Confidence: single-source (third-party guides; official page inaccessible).

19. **Google Workspace add-ons exist as a general platform, but the pages I could open say little about Docs.** The Workspace add-ons overview mentions Editor add-ons in general but does not list which editors they support, and it does not describe Marketplace or domain distribution. The Docs-specific quickstart and overview pages returned HTTP 404. Source: https://developers.google.com/workspace/add-ons/overview (accessed 2026-12-01). Confidence: single-source for the general fact; the Docs capabilities and distribution are unverified.

## What I could not find or confirm

- Whether an Office.js add-in can turn Track Changes on and insert revisions as tracked changes. The TrackedChange page covers reading, accepting and rejecting only. Confirm against the Word API reference before designing a redline feature.
- Comment-related APIs in Word (I did not confirm the requirement set or what they can do).
- Exact sideload steps for Word on the web. The sideload article links to platform-specific pages I did not open.
- Whether a law firm's IT or security review has a standard checklist for legal AI add-ins. I found no published guidance. Any checklist would have to come from firms or vendor security documents.
- Current pricing for any vendor (Spellbook, Harvey, Luminance). None of the pages I opened stated a price.
- iManage and NetDocuments official API documentation, the partner-registration process and their current scopes. Both are gated or returned errors, and I did not work around that.
- Google Docs add-on capabilities (read, edit, comments) and distribution (Marketplace versus domain-restricted). The Docs pages returned 404.
- A CLM-integration view for any vendor. None of the vendor pages I opened named a CLM integration.
- A standalone review tool comparison. I did not research specific products in this category.
- The LegalOn support article on centralized deployment. The search summary described it, but I did not follow its redirect.
- Current Microsoft Marketplace listing details for the four legal add-ins named above.

## Implications for Quantify

- **A Word add-in is feasible, and the read path is solid.** Quantify can read the clause under the cursor (or a selection) through the Word JavaScript API and show the graph evidence for it in a task pane. The write path for tracked changes needs a separate spike, because I could not confirm that inserting tracked revisions is supported.
- **The demo does not need a store listing.** A sideloaded task pane, served over HTTPS, is enough to show a real Word surface to a firm. Microsoft's own guidance says sideloading is for testing, so any pilot beyond the demo will need either admin deployment or Marketplace listing.
- **Admin deployment is the realistic pilot route.** Centralized deployment needs Exchange admin rights and specific licences, so a pilot depends on a firm's IT team, not only on the lawyers who want to use it. The firms' Microsoft 365 licences and any Exchange Online dependency should be checked at the start of each firm conversation.
- **Marketplace publication is a later step.** It needs validation across the platforms the add-in claims, so the first version should target one client (for example, Word on Windows) and say so.
- **DMS integration is a later phase.** iManage and NetDocuments access is gated, so Quantify should not plan a DMS integration for the demo.
- **Vendors reach lawyers mainly through Word.** Spellbook's homepage makes the Word claim, and the Word add-in listings suggest the category is standard. Harvey and Luminance pages did not name a Word add-in, so their delivery surfaces are not established by this research.
- **Google Docs is a weak fit for a law-firm demo.** Most firms draft in Word, and I found no evidence on the Docs add-on route that changes that.

Trade-off table (qualitative judgements from the sources above, not measured):

| Surface | Effort for a demo | Feels real to a lawyer | Who must approve it | Distribution | Main limit found |
|---|---|---|---|---|---|
| Word task-pane add-in, sideloaded | Low to medium. Needs a manifest and an HTTPS-hosted page. | High. Works inside Word on the selected clause. | Nobody, for testing only. | Sideload, testing only per Microsoft. | Not for production. Client-specific APIs. |
| Word add-in, centralized deployment | Medium. Needs firm admin and a compatible tenant. | High. | Firm's Exchange admin or Application Administrator. | Admin assigns to users and groups. | Licence, Exchange and group-nesting requirements. Up to 24 hours to appear. |
| Word add-in, Marketplace listing | High. Needs validation on every claimed platform. | High. | Marketplace validation, then the firm's admin to deploy. | Public Marketplace. | Certification effort; must work on each claimed client. |
| Web app (browser) | Low. A standard web page. | Medium. Lives outside the drafting flow. | Firm IT for browser and data hosting. | Link or internal hosting. | Not in the drafting flow. Data-handling review likely. |
| Google Docs add-on | Unverified. | Unverified. | Unverified. | Unverified (Marketplace or domain). | Could not confirm Docs capabilities from official pages. |
| DMS integration (iManage or NetDocuments) | High. Needs partner or developer access. | High for a firm that uses it. | DMS vendor and firm IT. | Vendor-managed. | Access is gated; no public API reference reached. |
| Standalone review tool (upload a file) | Low. | Low to medium. | Firm IT if hosted. | Link or internal hosting. | Context switch away from Word. |

## Recommendation (for Michael to decide)

For the demo, the lowest-effort surface that still feels real is a sideloaded Word task pane. It reads the selected clause through the Word JavaScript API, so the lawyer sees Quantify's evidence without leaving Word. Its effort is close to a web app, because the same HTTPS-hosted page can serve both, and Microsoft's testing guidance covers it. Reasoning: the demo's point is "evidence in the drafting flow", which a browser view does not show, and the sideload route avoids admin and store steps that would slow a demo. Keep a plain web view as the fallback if sideloading fails in the demo environment. Do not plan iManage, NetDocuments or Google Docs integrations for the demo, because the evidence for them is thin or gated.

## Open questions this raises for Michael

1. Which Word client will the demo run on (Word on Windows, Word on the web or Mac), and do you have a test Microsoft 365 tenant? Sideload steps vary by platform.
2. Does the demo need to write anything into the document (for example, a tracked insertion of a suggested clause)? If so, the tracked-change write path needs a separate spike.
3. Which firms are the first pilot targets? Their Microsoft 365 licences, Exchange setup and admin model will decide whether centralized deployment is possible.
4. Will public demo data be hosted on a public HTTPS URL, or on a machine you control? That choice affects the sideload and the firm's security questions.
5. Do you want to contact any vendor, DMS or firm IT for access or information? I did not, and the DMS routes are gated.
6. Who at a firm would approve an add-in: IT, knowledge management, or the practice group? The sources do not answer this.

## Sources (full list)

- https://learn.microsoft.com/en-us/office/dev/add-ins/word/word-add-ins-programming-overview (accessed 2026-12-01)
- https://learn.microsoft.com/en-us/javascript/api/requirement-sets/word/word-api-requirement-sets (accessed 2026-12-01)
- https://learn.microsoft.com/en-us/javascript/api/word/word.trackedchange (accessed 2026-12-01)
- https://learn.microsoft.com/en-us/office/dev/add-ins/publish/publish (accessed 2026-12-01)
- https://learn.microsoft.com/en-us/office/dev/add-ins/testing/test-debug-office-add-ins (accessed 2026-12-01)
- https://learn.microsoft.com/en-us/microsoft-365/admin/manage/centralized-deployment-of-add-ins (accessed 2026-12-01)
- https://spellbook.com/ (accessed 2026-12-01)
- https://spellbook.com/solutions-lp/law-firms (accessed 2026-12-01)
- https://www.harvey.ai/ (accessed 2026-12-01)
- https://www.luminance.com/ (accessed 2026-12-01)
- https://marketplace.microsoft.com/en-ca/product/wa200008933 (accessed 2026-12-01; search result only, not opened)
- https://learn.microsoft.com/connectors/imanagework (accessed 2026-12-01; search result only, not opened)
- https://docs.imanage.com (accessed 2026-12-01; search result only, not opened)
- https://nango.dev/docs/api-integrations/netdocuments.md (accessed 2026-12-01; search result only, not opened)
- https://support.netdocuments.com/hc/en-us/articles/205219850 (accessed 2026-12-01; HTTP 401, not read)
- https://developers.google.com/workspace/add-ons/overview (accessed 2026-12-01)
- Not reached (HTTP 404 or DNS failure): https://developers.google.com/apps-script/add-ons/editors/docs/overview (accessed 2026-12-01); https://developer.imanage.com/ (accessed 2026-12-01)
