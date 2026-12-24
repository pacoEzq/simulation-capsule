// Simcenter STAR-CCM+ Java Macro: TrimReportForAI.java
// ============================================
// Purpose: Reads a Simcenter STAR-CCM+ Summary Report HTML file and produces a trimmed
//          plain-text version optimized for AI/LLM consumption.
//
// Usage:   1. Open your simulation in Simcenter STAR-CCM+
//          2. Run this macro. It writes its own Summary Report as
//             <sim name>_summary.html next to the .sim, refuses it if the file
//             predates this run, and trims that one. To trim an existing
//             report instead, set REPORT_PATH_OVERRIDE below.
//          3. The trimmed output is saved as <report name>_AI.txt. Absolute
//             paths are cut to their last component; host and user names,
//             IPv4 addresses, licence servers (port@host) and e-mail addresses
//             are replaced by (redacted).
//
// What gets REMOVED (~90% token reduction):
//   - All HTML markup, CSS, table formatting
//   - Rendering Materials (colors, specular, roughness, sheen, etc.)
//   - 3D-CAD Models (geometry features, sketches, dimensions)
//   - Parts, Representations, Contacts (geometry metadata)
//   - Color Palettes, Screenplays, Layout/Solution Views
//   - Descriptions, Coordinate Systems, Parameterizations, Tables, Units
//   - Custom Trees, Idealizations, Data Set Functions, User Code
//   - Data Focus, Data Mappers, Summaries, Solution Histories
//   - All "Tags" rows (always empty [])
//   - All visual/display properties (Color, Opacity, Roughness, etc.)
//   - All empty "Error Message" rows
//   - All "Maximum Plot Samples" rows
//   - Tree-drawing characters (|, +-, `-) replaced by indentation
//
// What gets KEPT (physics-relevant for AI analysis):
//   - Session/Software/Hardware summary
//   - Continua (physics models, schemes, material properties)
//   - Regions (boundaries, boundary conditions, physics values)
//   - Operations (mesh operations, settings)
//   - Derived Parts (section planes, isosurfaces, thresholds)
//   - Monitors (tracked quantities, triggers)
//   - Reports (computed quantities, definitions)
//   - Solvers (URFs, linear solver settings, convergence)
//   - Stopping Criteria
//   - Motions, Reference Frames
//   - Automation (global parameters, user field functions)
//   - Solution (CPU time, time level, physical time)

import star.common.*;
import java.io.*;
import java.util.*;
import java.util.regex.*;

public class TrimReportForAI extends StarMacro {

    // ================================================================
    // CONFIGURATION
    // ================================================================
    
    // Set to a specific file path to trim that report instead of writing a new one.
    // Leave empty ("") to write <sim name>_summary.html next to the .sim and trim it.
    // An override is trimmed as it is: its age is not checked.
    private static final String REPORT_PATH_OVERRIDE = "";

    // A report written by this run may carry a modification time slightly before
    // the run started (file system resolution). Older than this, it is stale.
    private static final long FRESHNESS_SLACK_MS = 2000L;

    // Header keys whose value names a machine or a person.
    private static final Set<String> REDACT_KEYS = new HashSet<>(Arrays.asList(
        "Hosts", "Host", "Hostname", "User", "User Name"
    ));
    
    // Top-level tree sections to KEEP (all others are removed)
    private static final Set<String> KEEP_SECTIONS = new HashSet<>(Arrays.asList(
        "Continua",
        "Regions",
	"Representations",  // Contains mesh statistics (cells, faces, vertices)
        "Operations",
        "Derived Parts",
        "Monitors",
        "Reports",
        "Solvers",
        "Stopping Criteria",
        "Automation",
        "Motions",
        "Reference Frames"
    ));
    
    // Property keys to STRIP even from kept sections
    private static final Set<String> SKIP_PROPS = new HashSet<>(Arrays.asList(
        // Always-empty or non-informative
        "Tags", "Error Message",
        // Visual / display properties
        "Color", "Diffuse Color", "Specular Color", "Specular Tint",
        "Specular", "Absorption", "Reflection", "Refraction",
        "Index of Refraction", "Reverse Surface Orientation",
        "Roughness", "Transmission Weight", "Transmission Roughness",
        "Subsurface Scattering Distance", "Sheen Tint", "Sheen",
        "Metallic", "Emission Intensity", "Emission Color",
        "Clearcoat IOR", "Clear Coat Weight", "Clear Coat Roughness",
        "Attenuation Distance", "Attenuation Color", "Solid Volume",
        "Set Tangency at all Edges", "Opacity",
        "Override Upstream Color", "IsAssignedColor", "Display Resolution",
        // Redundant per-monitor/report settings
        "Maximum Plot Samples",
        "Synchronize Function Name", "Inverse Distance Weight"
    ));

    // ================================================================
    // MAIN ENTRY POINT
    // ================================================================
    
    @Override
    public void execute() {
        Simulation sim = getActiveSimulation();
        long startMillis = System.currentTimeMillis();
        
        // --- Locate report file ---
        String reportPath = REPORT_PATH_OVERRIDE;
        if (reportPath == null || reportPath.isEmpty()) {
            reportPath = writeOwnReport(sim, startMillis);
        } else if (!new File(reportPath).isFile()) {
            sim.println("[TrimReportForAI] ERROR: REPORT_PATH_OVERRIDE is not a file: " + reportPath);
            return;
        } else {
            sim.println("[TrimReportForAI] Using REPORT_PATH_OVERRIDE; its age is not checked.");
        }
        
        if (reportPath == null) {
            return;
        }
        
        sim.println("[TrimReportForAI] Input:  " + reportPath);
        
        // --- Read ---
        List<String> htmlLines;
        try {
            htmlLines = readFile(reportPath);
        } catch (IOException e) {
            sim.println("[TrimReportForAI] ERROR reading file: " + e.getMessage());
            return;
        }
        
        long origSize = estimateBytes(htmlLines);
        sim.println("[TrimReportForAI] Read " + htmlLines.size() + " lines (" + origSize + " bytes)");
        
        // --- Trim ---
        int[] redactions = new int[] { 0, 0 };
        String result = redact(processReport(htmlLines), redactions);
        sim.println("[TrimReportForAI] Redactions: " + (redactions[0] + redactions[1])
            + " (values " + redactions[0] + ", tokens inside a line " + redactions[1] + ")");
        sim.println("[TrimReportForAI] Omitted sections (" + omittedSections.size() + "): "
            + omittedSections);
        
        // --- Write ---
        String outPath = reportPath.replaceAll("(?i)\\.(html?)$", "") + "_AI.txt";
        try {
            writeFile(outPath, result);
        } catch (IOException e) {
            sim.println("[TrimReportForAI] ERROR writing file: " + e.getMessage());
            return;
        }
        
        long trimSize = result.length();
        double pct = (1.0 - (double) trimSize / origSize) * 100.0;
        sim.println("[TrimReportForAI] Output: " + outPath);
        sim.println(String.format("[TrimReportForAI] %,d bytes -> %,d bytes (%.1f%% reduction)",
                                  origSize, trimSize, pct));
    }
    
    // ================================================================
    // REPORT PROCESSING PIPELINE
    // ================================================================
    
    private String processReport(List<String> lines) {
        StringBuilder sb = new StringBuilder();
        
        // 1. Find structural boundaries
        int simPropsLine = -1;
        int solutionLine = -1;
        for (int i = 0; i < lines.size(); i++) {
            String ln = lines.get(i);
            if (ln.contains("<H3>Simulation Properties</H3>")) simPropsLine = i;
            if (ln.contains("<H3>Solution</H3>")) solutionLine = i;
        }
        
        // 2. Header block
        sb.append("============================================================\n");
        sb.append("STAR-CCM+ SIMULATION REPORT (AI-TRIMMED)\n");
        sb.append("============================================================\n");
        if (simPropsLine > 0) {
            sb.append(parseSimpleTable(lines, 0, simPropsLine));
        }
        
        // 3. Identify top-level tree sections
        Pattern secPat = Pattern.compile(
            "<tr[^>]*><td class=\"node\"><tt>(?:&nbsp;){2}\\+-(\\d+)&nbsp;</tt>(.*?)</td>"
        );
        
        List<int[]> ranges = new ArrayList<>();
        List<String> names = new ArrayList<>();
        
        for (int i = 0; i < lines.size(); i++) {
            Matcher m = secPat.matcher(lines.get(i));
            if (m.find()) {
                names.add(stripHtml(m.group(2)));
                ranges.add(new int[]{i, -1});
            }
        }
        for (int i = 0; i < ranges.size(); i++) {
            ranges.get(i)[1] = (i + 1 < ranges.size())
                ? ranges.get(i + 1)[0]
                : ((solutionLine > 0) ? solutionLine : lines.size());
        }
        
        // 4. Emit kept sections
        omittedSections.clear();
        for (int i = 0; i < names.size(); i++) {
            if (!KEEP_SECTIONS.contains(names.get(i))) omittedSections.add(names.get(i));
        }
        List<String> collapsedNodes = new ArrayList<>();
        StringBuilder props = new StringBuilder();
        for (int i = 0; i < names.size(); i++) {
            if (!KEEP_SECTIONS.contains(names.get(i))) continue;
            props.append("\n--- ").append(names.get(i)).append(" ---\n");
            props.append(collapseTables(parseTreeTable(lines, ranges.get(i)[0], ranges.get(i)[1]),
                                        collapsedNodes));
        }
        sb.append(trimBlock(omittedSections, collapsedNodes));

        sb.append("\n============================================================\n");
        sb.append("SIMULATION PROPERTIES\n");
        sb.append("============================================================\n");
        sb.append(props);
        
        // 5. Solution block
        if (solutionLine > 0) {
            sb.append("\n============================================================\n");
            sb.append("SOLUTION\n");
            sb.append("============================================================\n");
            sb.append(parseSimpleTable(lines, solutionLine, lines.size()));
        }
        
        return sb.toString();
    }
    
    // ================================================================
    // PARSER: Simple <td>key</td><td>value</td> tables (header/solution)
    // ================================================================
    
    // The top-level sections of the report that are not in KEEP_SECTIONS, in report order. They
    // are named in a [Trim] block after the hardware summary, so that a reader knows what the trim
    // left out before reading the properties: a section the list does not know (a new physics
    // model, a renamed node) would otherwise vanish without a trace. "[]" when nothing is left out.
    private final List<String> omittedSections = new ArrayList<>();

    private String trimBlock(List<String> omitted, List<String> collapsed) {
        StringBuilder sb = new StringBuilder();
        sb.append("\n[Trim]\n");
        sb.append("  Omitted Sections: [");
        for (int i = 0; i < omitted.size(); i++) {
            if (i > 0) sb.append(", ");
            sb.append(omitted.get(i));
        }
        sb.append("]\n");
        // Only when a table was collapsed, so that a report without one trims as before.
        if (!collapsed.isEmpty()) {
            sb.append("  Collapsed Nodes: [");
            for (int i = 0; i < collapsed.size(); i++) {
                if (i > 0) sb.append(", ");
                sb.append(collapsed.get(i));
            }
            sb.append("]\n");
        }
        return sb.toString();
    }

    // ================================================================
    // INPUT TABLES: a long list of like rows that the solver reads (the
    // reactions of a chemistry mechanism, a property table) is collapsed
    // ================================================================

    // A node with at least TABLE_MIN_ROWS child nodes, whose subtree takes at
    // least TABLE_MIN_CHARS characters, and with at least one field (a property
    // key or a child node name) present in TABLE_MIN_SHARE of its children, is
    // an input table. It keeps its node line and its own properties, and gets
    // three lines instead of its rows: Collapsed Children, the row count; Row
    // Fields, what a row holds, with a count for a field that not every row
    // has; and Rows Sha256, the sha256 of the rows exactly as this trim would
    // have written them (UTF-8, each line ended by a newline). No row is kept:
    // a sample fixed by rule answers no question. Its origin (mechanism,
    // database, generator) is in the properties of the nodes above, which stay.
    // The node is named, with its row count, in Collapsed Nodes of [Trim].
    private static final boolean COLLAPSE_TABLES = true;
    private static final int TABLE_MIN_ROWS = 50;
    private static final int TABLE_MIN_CHARS = 20000;
    private static final double TABLE_MIN_SHARE = 0.9;

    private static int indentOf(String ln) {
        int k = 0;
        while (k < ln.length() && ln.charAt(k) == ' ') {
            k++;
        }
        return k;
    }

    // Property lines sit at an indent of two whatever their depth; a node line
    // carries the depth of its node.
    private static boolean isProperty(String ln) {
        return indentOf(ln) == 2 && ln.contains(": ");
    }

    private static boolean isNode(String ln) {
        return ln.trim().length() > 0 && !isProperty(ln);
    }

    private static String propertyKey(String ln) {
        return ln.substring(0, ln.indexOf(": ")).trim();
    }

    private String collapseTables(String tree, List<String> collapsed) {
        if (!COLLAPSE_TABLES) {
            return tree;
        }
        boolean trailingNewline = tree.endsWith("\n");
        String body = trailingNewline ? tree.substring(0, tree.length() - 1) : tree;
        String[] ln = body.split("\n", -1);
        List<String> out = new ArrayList<>();
        int i = 0;
        while (i < ln.length) {
            String cur = ln[i];
            if (!isNode(cur)) {
                out.add(cur);
                i++;
                continue;
            }
            int d = indentOf(cur);
            int e = i + 1;
            while (e < ln.length && !(isNode(ln[e]) && indentOf(ln[e]) <= d)) {
                e++;
            }
            List<Integer> rows = new ArrayList<>();
            int chars = 0;
            for (int k = i + 1; k < e; k++) {
                chars += ln[k].length() + 1;
                if (isNode(ln[k]) && indentOf(ln[k]) == d + 2) {
                    rows.add(k);
                }
            }
            if (rows.size() < TABLE_MIN_ROWS || chars < TABLE_MIN_CHARS) {
                out.add(cur);
                i++;
                continue;
            }
            // fields of each row: its own property keys and its child node names
            Map<String, Integer> fieldRows = new LinkedHashMap<>();
            for (int r = 0; r < rows.size(); r++) {
                int a = rows.get(r);
                int b = (r + 1 < rows.size()) ? rows.get(r + 1) : e;
                Set<String> seen = new LinkedHashSet<>();
                boolean own = true;
                for (int k = a + 1; k < b; k++) {
                    if (isNode(ln[k])) {
                        own = false;
                        if (indentOf(ln[k]) == d + 4) {
                            seen.add(ln[k].trim());
                        }
                    } else if (own && isProperty(ln[k])) {
                        seen.add(propertyKey(ln[k]));
                    }
                }
                for (String f : seen) {
                    Integer c = fieldRows.get(f);
                    fieldRows.put(f, c == null ? 1 : c + 1);
                }
            }
            int common = 0;
            for (Integer c : fieldRows.values()) {
                common = Math.max(common, c);
            }
            if (common < TABLE_MIN_SHARE * rows.size()) {
                out.add(cur);
                i++;
                continue;
            }
            out.add(cur);
            for (int k = i + 1; k < rows.get(0); k++) {
                out.add(ln[k]);
            }
            StringBuilder fields = new StringBuilder();
            for (Map.Entry<String, Integer> f : fieldRows.entrySet()) {
                if (fields.length() > 0) {
                    fields.append(", ");
                }
                fields.append(f.getKey());
                if (f.getValue() < rows.size()) {
                    fields.append(" (").append(f.getValue()).append(")");
                }
            }
            StringBuilder raw = new StringBuilder();
            for (int k = rows.get(0); k < e; k++) {
                raw.append(ln[k]).append('\n');
            }
            out.add("  Collapsed Children: " + rows.size());
            out.add("  Row Fields: [" + fields + "]");
            out.add("  Rows Sha256: " + sha256Hex(raw.toString()));
            collapsed.add(cur.trim() + " (" + rows.size() + ")");
            i = e;
        }
        StringBuilder sb = new StringBuilder();
        for (int k = 0; k < out.size(); k++) {
            if (k > 0) {
                sb.append('\n');
            }
            sb.append(out.get(k));
        }
        if (trailingNewline) {
            sb.append('\n');
        }
        return sb.toString();
    }

    private static String sha256Hex(String s) {
        try {
            byte[] h = java.security.MessageDigest.getInstance("SHA-256")
                .digest(s.getBytes(java.nio.charset.StandardCharsets.UTF_8));
            StringBuilder sb = new StringBuilder();
            for (byte x : h) {
                sb.append(String.format("%02x", x & 0xff));
            }
            return sb.toString();
        } catch (java.security.NoSuchAlgorithmException ex) {
            throw new RuntimeException(ex);
        }
    }


    private String parseSimpleTable(List<String> lines, int start, int end) {
        StringBuilder sb = new StringBuilder();
        Pattern boldPat = Pattern.compile("<b>([^<]+)</b>");
        Pattern tdPat = Pattern.compile("<td[^>]*>(.*?)</td>");
        
        // First join all lines into <tr> blocks, since key and value <td>
        // may be on separate lines in Summary Report HTML.
        List<String> trBlocks = new ArrayList<>();
        StringBuilder currentTr = null;
        
        for (int i = start; i < end && i < lines.size(); i++) {
            String ln = lines.get(i);
            if (ln.contains("<H2>") || ln.contains("<H3>")) {
                if (currentTr != null) { trBlocks.add(currentTr.toString()); currentTr = null; }
                trBlocks.add(ln);
            } else if (ln.contains("<tr")) {
                if (currentTr != null) trBlocks.add(currentTr.toString());
                currentTr = new StringBuilder(ln);
            } else if (currentTr != null) {
                currentTr.append(" ").append(ln);
            }
        }
        if (currentTr != null) trBlocks.add(currentTr.toString());
        
        // Now parse the joined blocks
        for (String block : trBlocks) {
            // H2/H3 titles
            if (block.contains("<H2>") || block.contains("<H3>")) {
                String t = stripHtml(block).trim();
                if (!t.isEmpty()) sb.append(t).append("\n");
                continue;
            }
            
            // Bold section headers (Session Summary, Software Summary, etc.)
            Matcher bm = boldPat.matcher(block);
            if (bm.find() && !block.contains("class=\"node\"")) {
                sb.append("\n[").append(bm.group(1).trim()).append("]\n");
                continue;
            }
            
            // Key-value td pairs
            List<String> tds = new ArrayList<>();
            Matcher tm = tdPat.matcher(block);
            while (tm.find()) {
                String content = tm.group(1).replaceAll("<br>", " | ").replaceAll("<[^>]*>", "").trim();
                tds.add(content);
            }
            if (tds.size() >= 2 && !tds.get(0).isEmpty() && !tds.get(1).isEmpty()) {
                String val = tds.get(1)
                    .replace("&nbsp;", " ")
                    .replaceAll("\\s+", " ")
                    .trim();
                sb.append("  ").append(tds.get(0)).append(": ").append(val).append("\n");
            }
        }
        return sb.toString();
    }
    
    // ================================================================
    // PARSER: Nested tree-table (Simulation Properties)
    // ================================================================
    
    private String parseTreeTable(List<String> lines, int start, int end) {
        StringBuilder sb = new StringBuilder();
        // Column of each open ancestor's connector; depth = ancestors to the left.
        List<Integer> cols = new ArrayList<>();
        
        Pattern ttPat = Pattern.compile("<tt>(.*?)</tt>");
        // Lazy up to the closing </td>, not [^<]+: reversible reactions arrive unescaped
        // ("<b>2O+M<=>O2+M</b>") and the old class cut the name at "<".
        Pattern namePat = Pattern.compile("</tt>(?:<b>)?(.+?)(?:</b>)?</td>");
        Pattern keyPat = Pattern.compile("(?:first-)?prop-key\">([^<]+)</td>");
        Pattern valPat = Pattern.compile("(?:first-)?prop-value\">(?:<IT>)?([^<]+)(?:</IT>)?</td>");
        
        for (int i = start; i < end && i < lines.size(); i++) {
            String ln = lines.get(i);
            
            // Only process tree rows
            if (!ln.contains("class=\"node\"") 
                && !ln.contains("prop-key") 
                && !ln.contains("first-prop-key")) {
                continue;
            }
            
            // Extract property key/value
            String pKey = null, pVal = null;
            Matcher km = keyPat.matcher(ln);
            if (km.find()) pKey = km.group(1).trim();
            Matcher vm = valPat.matcher(ln);
            if (vm.find()) pVal = vm.group(1).trim();
            
            // Filter out unwanted properties
            if (pKey != null && SKIP_PROPS.contains(pKey)) continue;
            
            // Filter out empty values
            if (pVal != null && pVal.replace("&nbsp;", "").trim().isEmpty()) {
                pVal = null;
            }
            
            // Extract depth and node name
            String nodeName = null;
            int depth = 0;
            Matcher ttm = ttPat.matcher(ln);
            if (ttm.find()) {
                Matcher nm = namePat.matcher(ln);
                if (nm.find()) nodeName = nm.group(1).trim();
                depth = (nodeName != null) ? nodeDepth(ttm.group(1), cols)
                                           : computeDepth(ttm.group(1));
            }
            
            // Build output
            String indent = spaces(depth * 2);
            if (nodeName != null) {
                sb.append(indent).append(nodeName).append("\n");
                if (pKey != null && pVal != null) {
                    sb.append(indent).append("  ").append(pKey).append(": ").append(pVal).append("\n");
                }
            } else if (pKey != null && pVal != null) {
                sb.append(indent).append("  ").append(pKey).append(": ").append(pVal).append("\n");
            }
        }
        return sb.toString();
    }
    
    // ================================================================
    // UTILITIES
    // ================================================================
    
    /**
     * Depth of a node row from the column of its connector ("+-" or "`-").
     * Counting "|" alone loses a level under any ancestor that is a last
     * child, because the tree draws blanks there instead of "|".
     */
    private int nodeDepth(String ttContent, List<Integer> cols) {
        String s = ttContent.replace("&nbsp;", " ");
        int c = s.indexOf("+-");
        int c2 = s.indexOf("`-");
        if (c < 0 || (c2 >= 0 && c2 < c)) c = c2;
        if (c < 0) return computeDepth(ttContent);
        while (!cols.isEmpty() && cols.get(cols.size() - 1) >= c) cols.remove(cols.size() - 1);
        cols.add(c);
        return cols.size();
    }

    /** Compute tree depth from <tt> content ("|" = parent level, "+-" or "`-" = +1). */
    private int computeDepth(String ttContent) {
        String s = ttContent.replace("&nbsp;", " ");
        int d = 0;
        for (char c : s.toCharArray()) {
            if (c == '|') d++;
        }
        if (s.contains("+-") || s.contains("`-")) d++;
        return d;
    }
    
    /** Strip all HTML tags from a string. */
    private String stripHtml(String s) {
        return s.replaceAll("<[^>]*>", "");
    }
    
    /** Create a string of n space characters. */
    private String spaces(int n) {
        char[] arr = new char[n];
        Arrays.fill(arr, ' ');
        return new String(arr);
    }
    
    /**
     * Write this run's own Summary Report as <sim name>_summary.html next to the
     * .sim and return its path, or null after printing why. The name does not
     * depend on what else is in the folder, and a file older than this run is
     * refused: the macro never trims a report it did not just write.
     */
    private String writeOwnReport(Simulation sim, long startMillis) {
        File dir = new File(sim.getSessionDir());
        if (!dir.isDirectory()) {
            sim.println("[TrimReportForAI] ERROR: session directory not found: " + dir);
            return null;
        }
        File html = new File(dir, sim.getPresentationName() + "_summary.html");
        try {
            new SimulationSummaryReporter().report(sim, html.getAbsolutePath());
        } catch (Exception e) {
            sim.println("[TrimReportForAI] ERROR writing the Summary Report: " + e.getMessage());
            return null;
        }
        if (!html.isFile() || html.length() == 0L) {
            sim.println("[TrimReportForAI] ERROR: Summary Report was not written: " + html);
            return null;
        }
        if (html.lastModified() < startMillis - FRESHNESS_SLACK_MS) {
            sim.println("[TrimReportForAI] ERROR: " + html.getName()
                + " predates this run; refusing a stale report.");
            return null;
        }
        return html.getAbsolutePath();
    }

    // ================================================================
    // REDACTION (same rules as macros/extractor/output_exporter.java)
    // ================================================================

    // The report header carries the .sim location and host names. A value that
    // looks like an absolute path is cut to its last component; a value under a
    // REDACT_KEYS key is replaced. Then every line is searched for the same
    // things inside longer values: an absolute path is cut to its last
    // component, and an IPv4 address, a licence server written port@host and an
    // e-mail address are replaced.
    private static final Pattern PATH_TOKEN = Pattern.compile(
        "(?<![\\w\\\\/.:-])(?:[A-Za-z]:[\\\\/]|\\\\\\\\)[^\\s|,;\"'<>()\\[\\]]*"
        + "|(?<![^\\s\\[(\"'=,])/[\\w.~+-]+(?:/[\\w.~+@%-]*)+");
    private static final Pattern IPV4_TOKEN = Pattern.compile(
        "(?<![\\w.])(?:(?:25[0-5]|2[0-4]\\d|1?\\d?\\d)\\.){3}(?:25[0-5]|2[0-4]\\d|1?\\d?\\d)(?![\\w.])");
    private static final Pattern PORT_AT_HOST = Pattern.compile(
        "(?<![\\w.])\\d{2,5}@[A-Za-z0-9][\\w.-]*");
    private static final Pattern EMAIL_TOKEN = Pattern.compile(
        "[\\w.+-]+@[\\w-]+(?:\\.[\\w-]+)+");

    /** count[0]: whole values replaced; count[1]: tokens replaced inside a line. */
    private String redact(String text, int[] count) {
        String[] lines = text.split("\n", -1);
        StringBuilder sb = new StringBuilder();
        int[] tokens = new int[] { 0 };
        for (int i = 0; i < lines.length; i++) {
            String ln = lines[i];
            int colon = ln.indexOf(": ");
            if (colon > 0) {
                String key = ln.substring(0, colon).trim();
                String val = ln.substring(colon + 2);
                String newVal = val;
                if (REDACT_KEYS.contains(key)) {
                    newVal = "(redacted)";
                } else if (looksAbsolute(val.trim())) {
                    newVal = lastComponent(val.trim());
                }
                if (!newVal.equals(val)) {
                    ln = ln.substring(0, colon + 2) + newVal;
                    count[0]++;
                }
            }
            ln = redactTokens(ln, tokens);
            sb.append(ln);
            if (i < lines.length - 1) {
                sb.append('\n');
            }
        }
        count[1] += tokens[0];
        return sb.toString();
    }

    private static String redactTokens(String ln, int[] count) {
        Matcher m = PATH_TOKEN.matcher(ln);
        StringBuffer out = new StringBuffer();
        while (m.find()) {
            String token = m.group();
            String cut = token;
            while (cut.endsWith("/") || cut.endsWith("\\")) {
                cut = cut.substring(0, cut.length() - 1);
            }
            cut = lastComponent(cut);
            if (cut.length() == 0) {
                cut = "(redacted)";
            }
            if (!cut.equals(token)) {
                count[0]++;
            }
            m.appendReplacement(out, Matcher.quoteReplacement(cut));
        }
        m.appendTail(out);
        String s = out.toString();
        Pattern[] replaced = new Pattern[] { IPV4_TOKEN, PORT_AT_HOST, EMAIL_TOKEN };
        for (int k = 0; k < replaced.length; k++) {
            Matcher r = replaced[k].matcher(s);
            StringBuffer o = new StringBuffer();
            while (r.find()) {
                count[0]++;
                r.appendReplacement(o, "(redacted)");
            }
            r.appendTail(o);
            s = o.toString();
        }
        return s;
    }

    private static boolean looksAbsolute(String v) {
        if (v.length() >= 3 && Character.isLetter(v.charAt(0)) && v.charAt(1) == ':'
            && (v.charAt(2) == '\\' || v.charAt(2) == '/')) {
            return true;
        }
        if (v.startsWith("\\\\")) {
            return true;
        }
        return v.startsWith("/") && v.indexOf('/', 1) > 0;
    }

    private static String lastComponent(String v) {
        int cut = Math.max(v.lastIndexOf('/'), v.lastIndexOf('\\'));
        return cut >= 0 ? v.substring(cut + 1) : v;
    }
    
    /** Read all lines from a text file (UTF-8). */
    private List<String> readFile(String path) throws IOException {
        List<String> result = new ArrayList<>();
        BufferedReader br = new BufferedReader(
            new InputStreamReader(new FileInputStream(path), "UTF-8"));
        String line;
        while ((line = br.readLine()) != null) result.add(line);
        br.close();
        return result;
    }
    
    /** Write a string to a file (UTF-8). */
    private void writeFile(String path, String content) throws IOException {
        BufferedWriter bw = new BufferedWriter(
            new OutputStreamWriter(new FileOutputStream(path), "UTF-8"));
        bw.write(content);
        bw.close();
    }
    
    /** Estimate total byte count for a list of lines. */
    private long estimateBytes(List<String> lines) {
        long n = 0;
        for (String l : lines) n += l.length() + 1;
        return n;
    }
}
