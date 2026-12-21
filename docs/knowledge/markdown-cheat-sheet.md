# Markdown cheat sheet

> Reference version: 1.0 — 2026-12-21. Built-in Notes knowledge seed. This describes syntax, not a guarantee that every feature is implemented in Notes. Consult the runtime capability registry for current preview and export support.

## 1. Text formatting

| Format | Syntax |
| --- | --- |
| Bold | `**text**` |
| Italic | `*text*` |
| Bold and italic | `***text***` |
| Strikethrough (GFM) | `~~text~~` |
| Inline code | `` `code` `` |
| Underline (HTML) | `<u>text</u>` |
| Highlight (HTML) | `<mark>text</mark>` |
| Subscript (HTML) | `H<sub>2</sub>O` |
| Superscript (HTML) | `x<sup>2</sup>` |
| Escape punctuation | `\*literal asterisks\*` |

## 2. Headings
```markdown
# Heading 1
## Heading 2
### Heading 3
#### Heading 4
##### Heading 5
###### Heading 6
```
Use sequential levels and a logical document hierarchy.

## 3. Lists
```markdown
- First item
  - Nested item

1. Preparation
   - Review data
2. Implementation
   - Run tests

- [x] Completed
- [ ] Outstanding
```
Task lists are a GFM extension. Blank lines and indentation affect nesting.

## 4. Tables
```markdown
| Component | Quantity | Status |
| :--- | ---: | :---: |
| Motor | 2 | Complete |
| Switch | 5 | Pending |
| Relay | 10 | Complete |
```
Alignment: `:---` left, `---:` right, `:---:` centre. Escape literal pipes as `\|`. Rich merged cells, spans and complex content need a structured table or an explicitly supported extension.

## 5. Links and images
```markdown
[Link text](https://example.com)
![Description](image.png "Title")
[Email me](mailto:user@example.com)
[Manual](./manual.md)
[Installation](#installation)
<https://example.com>
```
Heading anchor generation varies by renderer. HTML sizing, where allowed: `<img src="diagram.png" alt="Diagram" width="400">`. Use escaped/sanitised links and accessible alt text.

## 6. Code blocks
Inline code: use backticks. Fenced blocks can use language identifiers for highlighting:
````markdown
```python
def calculate_power(voltage, current):
    return voltage * current
```
````
Common identifiers: `python`, `javascript`, `typescript`, `sql`, `bash`, `powershell`, `html`, `css`, `json`, `yaml`, `xml`, `cpp`, `mermaid`. Displayed code is never automatically executed.

## 7. Quotations and dividers
```markdown
> This is a quotation.
>
> A second paragraph.

---
```

## 8. Callouts and alerts (extension)
```markdown
> [!NOTE]
> Additional information.

> [!TIP]
> A useful recommendation.

> [!IMPORTANT]
> Essential information.

> [!WARNING]
> A potential problem.

> [!CAUTION]
> A significant risk.
```

## 9. Mermaid diagrams (extension)
````markdown
```mermaid
flowchart TD
    A[Start] --> B[Check data]
    B --> C{Valid?}
    C -->|Yes| D[Process data]
    C -->|No| E[Correct data]
    E --> B
    D --> F[Finish]
```

```mermaid
sequenceDiagram
    User->>Application: Submit request
    Application->>Database: Query data
    Database-->>Application: Return results
    Application-->>User: Display results
```

```mermaid
erDiagram
    SUPPLIER ||--o{ PURCHASE_ORDER : receives
    PURCHASE_ORDER ||--|{ ORDER_ITEM : contains
```
````
Other declarations include `classDiagram`, `gantt`, `stateDiagram-v2`, `mindmap`, `timeline`, `pie`, `gitGraph` and `sankey-beta`. Support depends on the bundled Mermaid version and output adapter.

## 10. Mathematical equations (LaTeX extension)
```markdown
$x^2$
$I_1$
$\frac{V}{R}$
$\sqrt{3}$
$\alpha,\beta,\Omega$
$\sum_{i=1}^{n} x_i$

$$
P = \sqrt{3} \times V \times I \times \cos\phi
$$
```

## 11. Footnotes (extension)
```markdown
This is a technical statement.[^1]

[^1]: Supporting information or reference.
```

## 12. Abbreviations (extension)
```markdown
The SCM system retrieves data from SAP.

*[SCM]: Supply Chain Management
*[PO]: Purchase Order
*[PR]: Purchase Requisition
```
Where supported, show the expansion on hover or focus. An abbreviation reference does not automatically make an entry approved for STE.

## 13. Definition lists (extension)
```markdown
Purchase Order
: A commercial document issued to a supplier.

Purchase Requisition
: An internal request to purchase goods or services.
```

## 14. Collapsible sections (sanitised HTML extension)
```html
<details>
<summary>Show technical details</summary>

Additional information goes here.

</details>
```

## 15. YAML front matter (extension)
Place metadata at the start of a document:
```yaml
---
title: Technical Specification
author: Document author
version: 1.0
status: Draft
classification: Internal
tags:
  - engineering
  - procurement
---
```

## 16. Comments, entities and page breaks
```html
<!-- Hidden comment -->
&copy; &reg; &trade; &deg; &plusmn; &Omega; &nbsp;
<div style="page-break-after: always;"></div>
```
Print page breaks and HTML attributes depend on the sanitiser and output renderer; prefer the structured page-break control when available.

## 17. Compatibility

| Feature | CommonMark | GFM specification | Extensions / platform features |
| --- | :---: | :---: | --- |
| Headings, paragraphs, lists, links, images, code, blockquotes, dividers | Yes | Yes | Yes |
| Tables, tasks, strikethrough | No | Yes | Yes |
| Footnotes, Mermaid, mathematical equations, callouts | No | No | Platform/renderer dependent (including GitHub.com) |
| Abbreviations, definition lists, YAML metadata, automatic TOC, page breaks | No | No | Renderer dependent |
| Raw HTML | Syntax supported | Syntax supported with restrictions | Sanitised allowlist and export limits |

Notes should aim for CommonMark + GFM, syntax highlighting, diagrams, math, editable tables, abbreviations/dictionaries, footnotes, references, TOC, metadata, callouts, collapsible sections and print controls. Current support must be derived from the installed renderer and export adapters; preserve source and report any lossy or unsupported output. Never enable unsafe HTML or execute source code simply because an example includes it.
