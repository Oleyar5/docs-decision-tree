### TL;DR

- A troubleshooting decision tree should follow explicit source branches and stop compilation when a branch target is missing or ambiguous.
- This project turns a small marked HTML guide into a validated graph and a self-contained browser application.
- The app supports choices, Back, Restart, and a visible node-path record without making model requests or storing user answers.
- The original example has five nodes, two questions, three outcomes, and four choice edges.
- Nstdata Crawl can retrieve source HTML; parsing, graph checks, and the offline interface belong to this repository.

## Make the guide executable without inventing its advice

An offline troubleshooting decision tree is useful when a guide already defines the questions, choices, and outcomes. A reader can follow the intended branch without searching a long page, while the author can inspect exactly which source node supplied each step.

The pipeline is `complete HTML observation → explicit guide nodes → graph validation → offline app`. The compiler does not generate diagnostic advice. It accepts a deliberately marked vocabulary and refuses a guide that cannot form a complete, reachable, acyclic branching flow.

The supplied scenario concerns a fictional preview application: whether a sample file exists and whether a grid appears. The outcomes are original example instructions, not operational guidance copied from a product manual. Several choices may share a later outcome, so the underlying representation is a directed acyclic graph even though the user interface behaves like a decision tree.

## Prepare a local environment and a complete source observation

The local compiler needs Python 3.12 or later and the pinned packages in `requirements.txt`. Run setup from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The fixture and compiler require no cloud credentials. Optional remote acquisition needs an active service key in `NSTDATA_API_KEY`, permission to retrieve the selected public page, and available service access. An authenticated Nstdata run was not performed for this package. The real installed SDK is tested against original localhost HTTP responses with a fictional token.

The [fixture note](fixtures/README.md) identifies the source as original fictional material. Its manifest records completion, success, a known successful target HTTP status, and an explicitly false truncation flag. The compiler requires exactly one accepted guide observation and no withheld page. An incomplete source cannot quietly become a smaller, apparently complete decision tree.

## Declare the nodes and choices in HTML

The HTML vocabulary marks a guide with `main[data-start]` and its nodes with `section[data-node-id]`. Every node declares a `data-kind` of `question` or `outcome` and contains one `[data-label]` field.

Question nodes have two to six choices. Each choice carries a `data-next` identifier and visible label text. An outcome has one `[data-result]` field and no further choices. Node IDs use a restricted lowercase vocabulary and must be unique within the guide.

The [Beautiful Soup selection API](https://www.crummy.com/software/BeautifulSoup/bs4/doc/) supplies parsing and selection. The marker names are application conventions authored here. Existing troubleshooting pages may not contain them. For another layout, create a reviewed adapter that maps the publisher's explicit branches to this vocabulary; do not treat nearby prose as a branch automatically.

The compiler accepts at most fifty nodes, bounds source files to two MiB, and requires observation paths to remain inside their manifest directory. These local limits make the example inspectable. They are not cloud quotas or claims about how much documentation a service can retrieve.

## Reject broken paths before producing an application

Graph validation checks every destination, the start node, cycles, and reachability. A missing `data-next` target is a failure even if the affected choice is rarely used. A node that no path can reach also fails compilation, because an orphan may indicate an omitted choice or an incorrect start declaration.

The implementation uses Python's [topological graph utilities](https://docs.python.org/3.12/library/graphlib.html) for cycle detection after validating references. A separate traversal verifies that every node is reachable from the chosen start. Duplicate choice labels are rejected because indistinguishable buttons would make the interface difficult to interpret.

Invalid input exits with code 1 and does not produce the application directory. The compiler does not drop the offending node and continue. That behavior keeps a publishing error visible before a reader encounters it.

## Generate and navigate the original example

The demonstration compiles the supplied guide into a new directory:

```bash
python tree.py demo --out runs/demo
```

The committed [tree JSON](examples/demo/tree.json), [compilation report](examples/demo/report.json), and [offline app](examples/demo/app.html) are outputs of the executed local example. The report summary is:

```json
{
  "nodes": 5,
  "questions": 2,
  "outcomes": 3,
  "edges": 4
}
```

Open `runs/demo/app.html` in a browser. Choosing Yes at the first question opens the preview question; choosing Yes again reaches the comparison outcome. Back removes the latest node from the visible path, and Restart returns to the starting question. Choosing No at the start reaches the sample-loading outcome.

The path record is JSON displayed in the page. It contains visited node IDs and the source URL and can be copied into a local issue or review note. The app does not upload the path or persist it after the page is closed. It also does not imply that an outcome solved an actual incident; it records navigation through the authored guide.

For your own accepted source, use the ordinary build command with the matching manifest:

```bash
python tree.py build --manifest fixtures/manifest.json --out runs/compiled-guide
```

Every run needs a fresh output directory. Existing files are rejected so a previously reviewed guide is not overwritten by a new compilation.

## Keep source text outside executable markup

The generated interface renders guide labels and outcomes as text. Embedded graph JSON escapes characters that could close its script container, and the application uses DOM node construction instead of inserting guide strings as HTML. The [textContent property](https://developer.mozilla.org/en-US/docs/Web/API/Node/textContent) is the relevant text boundary.

This design preserves a label containing angle brackets as visible text. It does not allow source HTML, event-handler attributes, or an unreviewed link to become executable application markup. The app needs no third-party scripts, network calls, or external assets to present the guide.

## Retrieve a source page when the adapter is ready

Nstdata Crawl supplies the HTML acquisition stage through the [Python SDK's content getter](https://docs.nstdata.io/docs/sdks/python/overview?utm_source=github-post&utm_content=docs-decision-tree). The collector requests HTML and retains task state before the compiler sees a source file. The local graph rules remain explicit and independent of acquisition.

**Credential gap:** this command needs your own valid service key and an authorized public URL. It was not executed against a live account for this repository. Replace the example URL with a supported page and review its markup before compilation.

```bash
python tree.py collect --url https://example.com/ --out captures/guide
```

Collection writes a capture record and manifest, plus an accepted body when available. The collector reads referenced HTML while the client is open. Unknown completeness remains a review state, and an uncertain response does not trigger another submission automatically.

## Verify branches and browser behavior together

The Python suite covers original counts, dangling edges, cycles, unreachable nodes, duplicate IDs and labels, unsupported node types, rejected observations, safe embedding, and no-overwrite behavior:

```bash
python -m unittest discover -s tests -v
```

The optional interface suite needs Node.js 22.12 or later and an existing Chromium installation. Set `PLAYWRIGHT_CHROMIUM_EXECUTABLE` to the browser when necessary and `PYTHON` to the prepared Python command. Local Chromium executed the documented choice, Back, Restart, and path-record interactions.

```bash
npm ci
npm run test:ui
```

Keep private incident details out of public fixtures. Review any real troubleshooting material for authorization, accuracy, and intended audience before publishing a compiled guide. Source attribution makes a branch traceable; it does not certify the advice.

## FAQ

**Q: Can the program infer a decision tree from arbitrary prose?**

No. The parser requires explicit node, choice, and outcome markers or a separately reviewed adapter that produces them.

**Q: What happens when a choice points to a missing node?**

Compilation fails before an app is written. Repair the source reference and rerun into a new directory.

**Q: Can two branches reach the same outcome?**

Yes. Shared reachable outcomes are supported as long as the complete graph has no cycles and all node identifiers remain unambiguous.

**Q: Are a reader's choices sent to a model or server?**

No. The generated app keeps its current node path in memory and displays it locally. It contains no model or telemetry call.

**Q: Does the workflow need a service key to run?**

No key is needed for original fixtures, compilation, local HTTP tests, or the offline app. Only optional remote collection needs credentials.

**Q: Does reaching an outcome confirm that an incident is resolved?**

No. An outcome is an authored instruction in the source guide. The application records the chosen path, not the real-world result of following it.
