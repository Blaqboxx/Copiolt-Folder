# AI Coding Agent Instructions

## Project Overview
This is a beginner HTML learning project demonstrating basic web page structure and image embedding.

## Current Codebase State
The project has significant HTML structural issues that need attention:

### Known Issues in [index.html](../index.html)
1. **Malformed HTML structure**: `<body>` tag is incorrectly nested inside `<head>`
2. **Unclosed title tag**: Missing opening `<title>` tag (line 3)
3. **Extraneous character**: Letter "i" appears after closing `</body>` tag (line 8)
4. **Image path mismatch**: References `images/mosh.jpg` but workspace contains `images/Dog.jfif`
5. **Trailing whitespace**: Extra spaces in image src attribute

## Correct HTML Structure Pattern
When editing or creating HTML files in this project, follow this structure:

```html
<!DOCTYPE html>
<html>
    <head>
        <title>Page Title</title>
    </head>
    <body>
        <!-- Content here -->
    </body>
</html>
```

## Asset Management
- Images are stored in `images/` directory
- Current asset: `Dog.jfif`
- When referencing images, use relative paths: `images/filename.ext`

## Fixing Workflow
When correcting HTML structure:
1. Ensure proper nesting: `<html>` → `<head>` + `<body>` as siblings
2. Remove any characters outside valid HTML tags
3. Verify all tags are properly opened and closed
4. Match image references to actual files in `images/` directory
5. Clean up trailing whitespace in attributes

## Development Notes
- This is a learning project focused on fundamental HTML syntax
- No build tools, frameworks, or dependencies required
- Open `index.html` directly in a browser to view changes
