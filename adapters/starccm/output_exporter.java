// output_exporter.java
// Capsule Extractor adapter, first of three (output_exporter, object_audit, manifest_writer). Simcenter STAR-CCM+ 2606.
// Runs on an already solved .sim and exports, under work/<card.body.alias>/, the raw plane tables of
// card.stations, the views of card.views, one plane image per station, render.json, a copy of
// card.json, setup.txt and the freshness record, and replaces the environment_placeholder of
// summary.json with the environment block read from setup.txt. card.json is read from the session
// directory; every station, view, part, range, colormap and title comes from it. It creates,
// renames and deletes no simulation object, with one exception: a view of card.views whose scene
// view_<s> the .sim does not have gets it created in memory, as t7/output_exporter.java did (H4), and
// so does the plane scene LLM_plane_<field> of a station image (H6), and so does the lookup table of
// card.body.colormap when it is viridis, cividis, inferno or magma and the .sim lacks it (H12c). It
// never saves the simulation, so nothing created outlives the session. Every other object it touches is
// resolved by name and a missing one throws with its name; the stations (planes, tables) must exist.
// Changing the parts of a displayer, a camera or a visibility is not creating. The capsule itself is assembled later, outside the session,
// by tools/extract_capsule.py.
// H6: the CSVs carry no comment line (the assembler writes the formation header from card.json). Each
// station's image shows stations[].image_field, else stations[].fields[0], in scene LLM_plane_<field>
// (displayers LLM_disp_plane_<field> and LLM_body_plane_<field>),
// created in memory like a view scene when the .sim lacks it. render.json holds the field and the
// scene inside planes[<stem>].
// H5: the cameras, origins and spacings of the stations come from card.json too; a view part is any
// boundary of the fluid region, Derived Part or region named in the card. When the case macro has
// written summary.json in the session directory, the exporter writes no scalar of its own: it checks
// that every card.references[].key is in that file and copies it to the point directory with the
// environment block added. Without it, summary.json of work/<alias>/ is used as before.
//
// Signatures come from run_macro.java and manifest_writer.java (same repository, compiled against
// 2606), from TrimReportForAI.java of the public simulation-capsule repository (plain Java only), or
// from the calls recorded in the 2606 GUI on 29.09 (displayer parts, legend lookup table) and on 30.09
// (legend label format). SPEC 3.3: the scene prints the field alone and CapsulePlate adds
// the title and colorbar bands with java.awt; the title annotations are gone. Anything else is marked
// TODO(unverified signature) with the reason.

import java.awt.Color;
import java.awt.Font;
import java.awt.FontMetrics;
import java.awt.Graphics2D;
import java.awt.RenderingHints;
import java.awt.image.BufferedImage;
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.math.BigDecimal;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.imageio.ImageIO;

import star.base.neo.DoubleVector;
import star.base.neo.NamedObject;
import star.base.report.Report;
import star.common.FieldFunction;
import star.common.Region;
import star.common.ScalarGlobalParameter;
import star.common.Simulation;
import star.common.SimulationSummaryReporter;
import star.common.StarMacro;
import star.common.XyzInternalTable;
import star.vis.AnnotationProp;
import star.vis.AutoRangeMode; // TODO(unverified signature): same import as run_macro.java
import star.vis.BackgroundColorMode;
import star.vis.ClipMode;
import star.vis.Legend;
import star.vis.LookupTableManager;
import star.vis.ParallelScale;
import star.vis.PartDisplayer;
import star.vis.LookupTable;
import star.vis.ScalarDisplayer;
import star.vis.ScalarFillMode;
import star.vis.Scene;
import star.vis.SolidBackgroundColor;
import star.vis.UserLookupTable; // TODO(unverified signature): class from the 2606 GUI recording, which imports star.vis.* (package inferred)
import star.vis.VisProjectionMode; // TODO(unverified signature): same import as run_macro.java
// TODO(unverified signature): package of the next one, imported in t7/output_exporter.java; star.vis is
// the inferred one. If javac rejects it, the class is in star.common or star.base.neo.
import star.vis.DisplayerVisibilityOverride;

public class output_exporter extends StarMacro {

    // ---------------------------------------------------------------- constants
    // card.json is looked up like run_macro.java looked up its properties file: session directory
    // first, then the directory of the .sim. The point directory is work/<card.body.alias>/.
    private static final String CARD_NAME = "card.json";
    private static final String LOG_PREFIX = "exporter: ";
    private static final String WORK_DIR = "work";
    private static final Object JSON_NULL = new Object();

    // Coordinate columns of every raw plane CSV, before the fields of its station. Since v12 the
    // tables hold field functions under these same names, so the header is taken as exported.
    private static final String[] COORD_COLUMNS = { "x_D", "y_D", "z_D" };
    // Coordinates closer than this (in D) are the same lattice value; also the slack on the body test.
    private static final double COORD_TOL = 1.0e-6;

    // Views and plane images (SPEC 3.3): the scene prints the field band only, at the size in pixels the
    // plate gives it, and the plate (CapsulePlate) adds the title above and the colorbar below or beside.
    // A view keeps the aspect of the former 1024 x 739 print, so the card's camera frames it as before;
    // a plane takes the aspect of its grid.
    private static final int VIEW_MAGNIFICATION = 1;
    private static final double VIEW_ASPECT = 1024.0 / 739.0;
    // Scene background behind the field: CapsulePlate.BACKGROUND, as fractions for the scene.
    private static final double[] SCENE_BACKGROUND = { 0xf2 / 255.0, 0xf2 / 255.0, 0xf2 / 255.0 };
    // card.body.colormap when the card does not give one (SPEC 3.3 C).
    private static final String DEFAULT_COLORMAP = "viridis";

    // A summary report older than the start of this macro (minus file-time granularity) is stale.
    private static final long FRESHNESS_SLACK_MS = 2000L;

    // Plane images (contract v10): one scene, pointed at section_<stem> and rendered once per station.
    // One scene per image field, named after the field function (v12: label and function name are the same).
    private static final String PLANE_SCENE = "LLM_plane_";
    private static final String PLANE_DISP = "LLM_disp_plane_";
    private static final String PLANE_BODY = "LLM_body_plane_";
    // Every camera (card.stations[].camera, card.views[].camera) is in the lab frame in metres with
    // D in metres, read in requireUnitD and used to scale the cameras (card.body.length.parameter names
    // another parameter, or none: cameras in metres).

    // summary.json: written by the case macro in the session directory (H5) or, before, by run mode in
    // the point directory.
    private static final String SUMMARY_NAME = "summary.json";

    // Scene created for a view whose scene the .sim lacks (as t7/output_exporter.java, spec 3.1,
    // signature 12): createScalarScene gives the displayers "Scalar 1" and "Outline 1"; the first is
    // renamed disp_<s>, the second is hidden and keeps its name.
    private static final String NEW_SCALAR = "Scalar 1";
    private static final String NEW_OUTLINE = "Outline 1";
    // Tick values of the colorbar drawn by CapsulePlate, the label format of run_macro.java.
    private static final String COLOR_BAR_LABEL_FORMAT = "%.2f";

    // card.body.colormap values imported from colormaps/<name>.colormap (next to the macro, else in the
    // session directory) when the .sim has no table of that name (H12c). Any other value must be a table
    // of the .sim already; grayscale is the predefined one.
    private static final Set<String> IMPORTABLE_COLORMAPS = new HashSet<String>(Arrays.asList(
        "viridis", "cividis", "inferno", "magma"));
    private static final String COLORMAP_DIR = "colormaps";

    // environment of summary.json (SPEC 0.4, 4.2.1): its five keys, the Version: line field each one
    // is copied from (null: solver, which is not on that line), the product name SPEC 4.2.1 fixes for
    // solver, and the placeholder run_macro.java writes.
    private static final String[] ENVIRONMENT_KEYS = { "solver", "version", "build", "platform", "precision" };
    private static final String[] ENVIRONMENT_FIELDS = { null, "PresentationVersion", "ReleaseNumber", "BuildArch", "BuildEnv" };
    private static final String ENVIRONMENT_SOLVER = "Simcenter STAR-CCM+";
    private static final String ENVIRONMENT_PLACEHOLDER = "environment_placeholder";

    // ---------------------------------------------------------------- TrimReportForAI configuration
    // Ported from TrimReportForAI.java (simulation-capsule, adapters/starccm/): top-level sections kept, and
    // property keys stripped even from kept sections.
    private static final Set<String> KEEP_SECTIONS = new HashSet<String>(Arrays.asList(
        "Continua",
        "Regions",
        "Representations",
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

    private static final Set<String> SKIP_PROPS = new HashSet<String>(Arrays.asList(
        "Tags", "Error Message",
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
        "Maximum Plot Samples",
        "Synchronize Function Name", "Inverse Distance Weight"
    ));

    // Header keys whose value names a machine or a person. Not in TrimReportForAI: added because the
    // macro may not write user names or external identifiers.
    private static final Set<String> REDACT_KEYS = new HashSet<String>(Arrays.asList(
        "Hosts", "Host", "Hostname", "User", "User Name"
    ));

    // ---------------------------------------------------------------- session state
    private Simulation sim;
    private long startMillis;
    private File sessionBase;
    private File cardFile;
    private File pointDir;
    private File runLog;
    private String nnnn;
    private long reTarget;

    // From card.json.
    private String alias;
    private String groupSymbol;
    private String fluidRegion;
    private String colormap;
    private boolean colormapImported; // the table was imported by this run (not saved)
    private String colormapFrom; // "macro_directory" or "session_directory" when imported; null otherwise
    // 2D region (same test as station_builder): no grid_<stem> nor section_<stem>; the stations are the
    // line probes grid_<stem>_rNN and what would paint section_<stem> paints the fluid region instead.
    private boolean twoD;
    private Double halfWidth; // card.body.half_width; null: no missing node is excused
    private String unitParameter = "D"; // card.body.length.parameter; absent: "D"; null: none checked
    private double cameraScale = 1.0;    // SI value of unitParameter: card cameras are in units of it
    private boolean cameraScaleResolved;
    private String formationFields; // card.body.formation.fields, in the titles of the images
    private String regimeKind; // card.body.regime.kind, in the titles of the views; null: absent
    private final List<String> bodyBoundaries = new ArrayList<String>(); // card.body.body_boundaries.names
    private final Map<String, Boolean> planeCreate = new LinkedHashMap<String, Boolean>(); // image field -> scene absent
    private final List<String> referenceKeys = new ArrayList<String>(); // card.references[].key
    private final List<Station> stations = new ArrayList<Station>();
    private final List<View> views = new ArrayList<View>();

    // summary.json of the case macro in the session directory; null: run mode's, in the point directory.
    private File caseSummary;

    // From summary.json of run mode, for the titles (not read from the case macro's).
    private String status;
    private long iterations;

    // One entry of card.stations. axes: the two in-plane coordinate columns, then the constant one;
    // grid and origin follow the order of the two in-plane ones.
    private static final class Station {
        String stem;
        String imageField; // stations[].image_field, else fields[0]
        double value;
        int[] grid;
        double[] origin;
        double spacing;
        int rowsExpected;
        int[] axes;
        String[] columns;
        int rowsWritten;
        int missingInBody;
        boolean lines; // 2D: grid_<stem> is the grid[1] LineParts grid_<stem>_rNN
        boolean vertexData; // LLM_table_<stem> "Data on Vertices" as read after the export (SPEC 0.19, 3.6)
        Camera camera;
    }

    // One entry of card.views. Scene and displayer are named after the file: view_<s>.png is
    // shown by scene view_<s> and displayer disp_<s>.
    private static final class View {
        String file;
        String scene;
        String displayer;
        String field;
        String parts; // as render.json writes it: the card's text, or its array joined by ", "
        String[] partNames;
        double[] range;
        Camera camera;
        boolean create; // scene view_<s> absent from the .sim: createViewScene builds it before the print
        String stem; // file without view_ and .png, in the title
        String rangeText; // the two range numbers as the card writes them, "<lo> to <hi>"
        String orientation; // views[].orientation; null: left out of the title
        String question; // views[].question; null: not written to render.json
        Integer levels; // views[].levels (2..512); null: legend levels untouched
        boolean fillNode; // views[].fill is "node"
        String formation; // views[].formation (SPEC 3.3 v2); null: body.formation.fields in the title
        Boolean axes; // views[].axes; null: axes visibility untouched
    }

    // A camera of the card; projection, when given, must be 1 (parallel).
    private static final class Camera {
        double[] focal;
        double[] position;
        double[] viewUp;
        double scale;
    }

    // ================================================================= entry point
    public void execute() {
        sim = getActiveSimulation();
        startMillis = System.currentTimeMillis();
        try {
            readCard(loadCard());
            nnnn = four(reTarget);
            resolvePointDir();
            log("start card=" + CARD_NAME + " alias=" + alias + " " + groupSymbol + "=" + reTarget
                + " point=" + rel(pointDir) + " summary=" + (caseSummary != null ? "case macro" : "run mode"));

            requireNoGrayscaleField();
            ensureColormap();
            checkObjects();
            readSummary();
            exportPlanes();
            String viewsJson = exportViews();
            exportPlaneImages(viewsJson);
            copyCard();
            File setup = writeSetupTxt();
            checkStaleness(setup);
            writeEnvironment(setup);

            log("done");
        } catch (RuntimeException e) {
            fail(e);
            throw e;
        }
    }

    // ================================================================= card.json / point directory
    // Same lookup order as run_macro.loadProperties: session directory first, then the directory
    // returned by Simulation.getSessionDirFile(). Returns the parsed root object.
    private Map<String, Object> loadCard() {
        String sessionDir = null;
        try {
            sessionDir = sim.getSessionDir();
        } catch (Exception e) {
            sessionDir = null;
        }
        File candidate = null;
        if (sessionDir != null && sessionDir.length() > 0) {
            File f = new File(sessionDir, CARD_NAME);
            if (f.isFile()) {
                candidate = f;
            }
        }
        if (candidate == null) {
            File simDir = null;
            try {
                simDir = sim.getSessionDirFile();
            } catch (Exception e) {
                simDir = null;
            }
            if (simDir != null) {
                File f = new File(simDir, CARD_NAME);
                if (f.isFile()) {
                    candidate = f;
                }
            }
        }
        if (candidate == null) {
            throw new RuntimeException("output_exporter: could not locate '" + CARD_NAME
                + "' in the session directory nor in the directory of the .sim file.");
        }
        cardFile = candidate;
        String text = new String(readBytes(candidate), StandardCharsets.UTF_8);
        if (text.length() > 0 && text.charAt(0) == '\uFEFF') {
            text = text.substring(1);
        }
        return asObject(parseJson(text, CARD_NAME), CARD_NAME + " root");
    }

    // card.body, card.stations and card.views into the session state; anything missing or of the
    // wrong type throws with its dotted path.
    private void readCard(Map<String, Object> card) {
        long version = requireLong(card, CARD_NAME, "card_version");
        if (version != 0L) {
            throw new RuntimeException("output_exporter: " + CARD_NAME + " card_version is " + version + ", expected 0.");
        }
        alias = requireString(card, CARD_NAME, "body", "alias");
        if (alias.length() == 0 || alias.indexOf('/') >= 0 || alias.indexOf('\\') >= 0 || alias.startsWith(".")) {
            throw new RuntimeException("output_exporter: " + CARD_NAME + " body.alias '" + alias + "' is not a directory name.");
        }
        groupSymbol = requireString(card, CARD_NAME, "body", "group", "symbol");
        reTarget = requireLong(card, CARD_NAME, "body", "group", "value");
        fluidRegion = requireString(card, CARD_NAME, "body", "fluid_region", "name");
        Map<String, Object> body = asObject(member(card, CARD_NAME, "body"), CARD_NAME + " body");
        // Absent or null: viridis, imported from colormaps/ (SPEC 3.3 C); any other value is a name.
        Object cm = body.get("colormap");
        if (cm == null || cm == JSON_NULL) {
            colormap = DEFAULT_COLORMAP;
            log(CARD_NAME + " body.colormap absent: default '" + DEFAULT_COLORMAP + "'");
        } else {
            colormap = requireString(card, CARD_NAME, "body", "colormap");
        }
        // half_width is a number or, like the other entries of body, an object {"value": <number>,
        // "source": ...}; null, absent or a null value means no missing node is excused.
        Object hw = body.get("half_width");
        if (hw instanceof Map) {
            Object hv = ((Map<?, ?>) hw).get("value");
            halfWidth = hv == null || hv == JSON_NULL ? null
                : Double.valueOf(requireDouble(card, CARD_NAME, "body", "half_width", "value"));
        } else if (hw == null || hw == JSON_NULL) {
            halfWidth = null;
        } else {
            halfWidth = Double.valueOf(requireDouble(card, CARD_NAME, "body", "half_width"));
        }
        // length.parameter names the global parameter that must read 1 m. Absent means "D", as in the
        // cube cards; null means the cameras are declared in metres and no parameter is checked.
        Object len = body.get("length");
        if (len instanceof Map && ((Map<?, ?>) len).containsKey("parameter")) {
            Object lp = ((Map<?, ?>) len).get("parameter");
            if (lp == null || lp == JSON_NULL) {
                unitParameter = null;
            } else if (lp instanceof String && ((String) lp).length() > 0) {
                unitParameter = (String) lp;
            } else {
                throw new RuntimeException("output_exporter: " + CARD_NAME + " body.length.parameter is neither a name nor null.");
            }
        }
        // Goes into the title of every image, so a line break cannot be copied.
        formationFields = requireString(card, CARD_NAME, "body", "formation", "fields");
        if (formationFields.indexOf('\n') >= 0 || formationFields.indexOf('\r') >= 0) {
            throw new RuntimeException("output_exporter: " + CARD_NAME + " body.formation.fields holds a line break.");
        }
        Object regime = body.get("regime");
        if (regime instanceof Map && ((Map<?, ?>) regime).containsKey("kind")) {
            Object kind = ((Map<?, ?>) regime).get("kind");
            if (!(kind instanceof String) || ((String) kind).indexOf('\n') >= 0 || ((String) kind).indexOf('\r') >= 0) {
                throw new RuntimeException("output_exporter: " + CARD_NAME + " body.regime.kind is not a one-line string.");
            }
            regimeKind = (String) kind;
        }
        // The body outline of a plane scene created in memory shows these boundaries; optional otherwise.
        Object bb = body.get("body_boundaries");
        if (bb instanceof Map && ((Map<?, ?>) bb).get("names") instanceof List) {
            List<?> names = (List<?>) ((Map<?, ?>) bb).get("names");
            for (int k = 0; k < names.size(); k++) {
                if (!(names.get(k) instanceof String)) {
                    throw new RuntimeException("output_exporter: " + CARD_NAME + " body.body_boundaries.names[" + k
                        + "] is not a string.");
                }
                bodyBoundaries.add((String) names.get(k));
            }
        }

        List<Object> refs = requireList(card, CARD_NAME, "references");
        for (int i = 0; i < refs.size(); i++) {
            String where = CARD_NAME + " references[" + i + "]";
            referenceKeys.add(requireString(asObject(refs.get(i), where), where, "key"));
        }

        List<Object> st = requireList(card, CARD_NAME, "stations");
        // An empty list is valid (a card with no planes): nothing of planes/ is required or exported.
        Set<String> stems = new HashSet<String>();
        for (int i = 0; i < st.size(); i++) {
            String where = "stations[" + i + "]";
            Map<String, Object> m = asObject(st.get(i), CARD_NAME + " " + where);
            Station s = new Station();
            s.stem = requireString(m, CARD_NAME + " " + where, "stem");
            if (!stems.add(s.stem)) {
                throw new RuntimeException("output_exporter: " + CARD_NAME + " has two stations '" + s.stem + "'.");
            }
            String axis = requireString(m, CARD_NAME + " " + where, "axis");
            int c = "x".equals(axis) ? 0 : "y".equals(axis) ? 1 : "z".equals(axis) ? 2 : -1;
            if (c < 0) {
                throw new RuntimeException("output_exporter: station '" + s.stem + "': axis '" + axis + "' is not x, y or z.");
            }
            s.axes = c == 0 ? new int[] { 1, 2, 0 } : c == 1 ? new int[] { 0, 2, 1 } : new int[] { 0, 1, 2 };
            s.value = requireDouble(m, CARD_NAME + " " + where, "value");
            List<Object> grid = requireList(m, CARD_NAME + " " + where, "grid");
            if (grid.size() != 2) {
                throw new RuntimeException("output_exporter: station '" + s.stem + "': grid has " + grid.size()
                    + " entries, expected 2.");
            }
            long g0 = integerOf(grid.get(0), "station '" + s.stem + "' grid[0]");
            long g1 = integerOf(grid.get(1), "station '" + s.stem + "' grid[1]");
            if (g0 < 2 || g1 < 2 || g0 * g1 > Integer.MAX_VALUE) {
                throw new RuntimeException("output_exporter: station '" + s.stem + "': grid [" + g0 + ", " + g1
                    + "] is not a lattice.");
            }
            s.grid = new int[] { (int) g0, (int) g1 };
            s.rowsExpected = (int) (g0 * g1);
            s.origin = doubles(requireList(m, CARD_NAME + " " + where, "origin"), 2, "station '" + s.stem + "' origin");
            s.spacing = requireDouble(m, CARD_NAME + " " + where, "spacing");
            if (!(s.spacing > 0.0) || Double.isInfinite(s.spacing)) {
                throw new RuntimeException("output_exporter: station '" + s.stem + "': spacing " + s.spacing + " is not positive.");
            }
            s.camera = readCamera(m, CARD_NAME + " " + where, "station '" + s.stem + "'");
            List<Object> fields = requireList(m, CARD_NAME + " " + where, "fields");
            s.columns = new String[COORD_COLUMNS.length + fields.size()];
            for (int k = 0; k < COORD_COLUMNS.length; k++) {
                s.columns[k] = COORD_COLUMNS[k];
            }
            for (int k = 0; k < fields.size(); k++) {
                if (!(fields.get(k) instanceof String)) {
                    throw new RuntimeException("output_exporter: station '" + s.stem + "': fields[" + k + "] is not a string.");
                }
                s.columns[COORD_COLUMNS.length + k] = (String) fields.get(k);
            }
            Object imf = m.get("image_field");
            if (imf == null || imf == JSON_NULL) {
                if (fields.isEmpty()) {
                    throw new RuntimeException("output_exporter: station '" + s.stem + "': no image_field and no fields.");
                }
                s.imageField = (String) fields.get(0);
            } else if (imf instanceof String && fields.contains(imf)) {
                s.imageField = (String) imf;
            } else {
                throw new RuntimeException("output_exporter: station '" + s.stem + "': image_field " + imf
                    + " is not one of its fields.");
            }
            stations.add(s);
        }

        List<Object> vw = requireList(card, CARD_NAME, "views");
        for (int i = 0; i < vw.size(); i++) {
            String where = CARD_NAME + " views[" + i + "]";
            Map<String, Object> m = asObject(vw.get(i), where);
            View v = new View();
            v.file = requireString(m, where, "file");
            if (!v.file.startsWith("view_") || !v.file.endsWith(".png") || v.file.indexOf('/') >= 0
                || v.file.indexOf('\\') >= 0 || v.file.length() <= "view_.png".length()) {
                throw new RuntimeException("output_exporter: " + where + " file '" + v.file + "' is not view_<name>.png.");
            }
            String s = v.file.substring("view_".length(), v.file.length() - ".png".length());
            v.scene = "view_" + s;
            v.displayer = "disp_" + s;
            v.field = requireString(m, where, "field");
            // parts: one text of names separated by commas, or an array of names.
            Object parts = member(m, where, "parts");
            String[] names;
            if (parts instanceof String) {
                v.parts = (String) parts;
                names = v.parts.split(",");
            } else if (parts instanceof List) {
                List<?> l = (List<?>) parts;
                names = new String[l.size()];
                for (int k = 0; k < names.length; k++) {
                    if (!(l.get(k) instanceof String)) {
                        throw new RuntimeException("output_exporter: view '" + v.file + "': parts[" + k + "] is not a string.");
                    }
                    names[k] = (String) l.get(k);
                }
                v.parts = String.join(", ", names);
            } else {
                throw new RuntimeException("output_exporter: view '" + v.file + "': parts is neither a string nor an array.");
            }
            if (names.length == 0) {
                throw new RuntimeException("output_exporter: view '" + v.file + "': parts is empty.");
            }
            for (int k = 0; k < names.length; k++) {
                names[k] = names[k].trim();
                if (names[k].length() == 0) {
                    throw new RuntimeException("output_exporter: view '" + v.file + "': parts '" + v.parts + "' has an empty name.");
                }
            }
            v.partNames = names;
            List<Object> rangeList = requireList(m, where, "range");
            v.range = doubles(rangeList, 2, "view '" + v.file + "' range");
            v.rangeText = ((JsonNumber) rangeList.get(0)).raw + " to " + ((JsonNumber) rangeList.get(1)).raw;
            v.stem = s;
            v.orientation = optionalLine(m, where, "orientation");
            v.question = optionalLine(m, where, "question");
            v.formation = optionalLine(m, where, "formation");
            if (m.containsKey("levels")) {
                long n = integerOf(m.get("levels"), where + " levels");
                if (n < 2L || n > 512L) {
                    throw new RuntimeException("output_exporter: " + where + " levels " + n + " is not in 2..512.");
                }
                v.levels = Integer.valueOf((int) n);
            }
            if (m.containsKey("fill")) {
                if (!"node".equals(m.get("fill"))) {
                    throw new RuntimeException("output_exporter: " + where + " fill is not \"node\".");
                }
                v.fillNode = true;
            }
            if (m.containsKey("axes")) {
                if (!(m.get("axes") instanceof Boolean)) {
                    throw new RuntimeException("output_exporter: " + where + " axes is not true or false.");
                }
                v.axes = (Boolean) m.get("axes");
            }
            v.camera = readCamera(m, where, "view '" + v.file + "'");
            views.add(v);
        }
    }

    // An optional text member of a view; absent gives null, anything but a one-line string throws.
    private static String optionalLine(Map<String, Object> m, String where, String key) {
        if (!m.containsKey(key)) {
            return null;
        }
        Object o = m.get(key);
        if (!(o instanceof String) || ((String) o).indexOf('\n') >= 0 || ((String) o).indexOf('\r') >= 0) {
            throw new RuntimeException("output_exporter: " + where + " " + key + " is not a one-line string.");
        }
        return (String) o;
    }

    // camera of a station or a view: focal_point, position, view_up, parallel_scale and, if given,
    // projection, which must be 1: only setProjectionMode(PARALLEL) is in the macros of this chain.
    private static Camera readCamera(Map<String, Object> m, String where, String label) {
        Camera c = new Camera();
        c.focal = doubles(requireList(m, where, "camera", "focal_point"), 3, label + " camera.focal_point");
        c.position = doubles(requireList(m, where, "camera", "position"), 3, label + " camera.position");
        c.viewUp = doubles(requireList(m, where, "camera", "view_up"), 3, label + " camera.view_up");
        c.scale = requireDouble(m, where, "camera", "parallel_scale");
        if (asObject(member(m, where, "camera"), where + " camera").containsKey("projection")) {
            long projection = requireLong(m, where, "camera", "projection");
            if (projection != 1L) {
                throw new RuntimeException("output_exporter: " + label + ": camera.projection " + projection
                    + " is not 1 (parallel).");
            }
        }
        return c;
    }

    // summary.json numbers the titles carry, read once; sweep.value must be card.body.group.value.
    // The case macro's summary.json is only checked: every card.references[].key must be a key of it,
    // at any depth; the first one missing stops the macro with its name.
    private void readSummary() {
        if (caseSummary != null) {
            Object root = parseJson(readText(caseSummary), SUMMARY_NAME);
            asObject(root, SUMMARY_NAME + " root");
            for (int i = 0; i < referenceKeys.size(); i++) {
                if (!hasKey(root, referenceKeys.get(i))) {
                    throw new RuntimeException("output_exporter: card.references key '" + referenceKeys.get(i)
                        + "' is not in " + SUMMARY_NAME + " of the case macro.");
                }
            }
            log(SUMMARY_NAME + " of the case macro holds the " + referenceKeys.size() + " card.references keys");
            return;
        }
        String json = readText(new File(pointDir, SUMMARY_NAME));
        status = jsonString(json, "convergence", "status");
        iterations = jsonLong(json, "convergence", "iterations");
        long value = jsonLong(json, "sweep", "value");
        if (value != reTarget) {
            throw new RuntimeException("output_exporter: summary.json sweep.value is " + value
                + " but card.body.group.value is " + reTarget + ".");
        }
    }

    // A key of an object anywhere in the parsed document.
    private static boolean hasKey(Object node, String key) {
        if (node instanceof Map) {
            Map<?, ?> m = (Map<?, ?>) node;
            if (m.containsKey(key)) {
                return true;
            }
            for (Object v : m.values()) {
                if (hasKey(v, key)) {
                    return true;
                }
            }
        } else if (node instanceof List) {
            for (Object v : (List<?>) node) {
                if (hasKey(v, key)) {
                    return true;
                }
            }
        }
        return false;
    }

    // card.json as read goes into the point directory, byte for byte.
    private void copyCard() {
        File out = new File(pointDir, CARD_NAME);
        try {
            Files.copy(cardFile.toPath(), out.toPath(), StandardCopyOption.REPLACE_EXISTING);
        } catch (Exception e) {
            throw new RuntimeException("output_exporter: could not copy '" + CARD_NAME + "' to '" + rel(out) + "'.");
        }
        log(rel(out) + " copied bytes=" + out.length());
    }

    // Same base as run_macro.sessionRelativeDir. With summary.json of the case macro in the session
    // directory, the point directory and its run_log.txt are created if missing. Without it, the point
    // directory is not created here: run mode must already have written it. Only planes/ and views/
    // are created, inside it.
    private void resolvePointDir() {
        String sessionDir = sim.getSessionDir();
        if (sessionDir != null && sessionDir.length() > 0) {
            sessionBase = new File(sessionDir);
        } else {
            sessionBase = sim.getSessionDirFile();
        }
        String relative = WORK_DIR + File.separator + alias;
        File dir = new File(sessionBase, relative);
        File fromCase = new File(sessionBase, SUMMARY_NAME);
        if (fromCase.isFile()) {
            caseSummary = fromCase;
            if (!dir.isDirectory() && !dir.mkdirs()) {
                throw new RuntimeException("output_exporter: could not create directory '" + relative + "'.");
            }
            pointDir = dir;
            runLog = new File(dir, "run_log.txt"); // appendLine creates it
            return;
        }
        if (!dir.isDirectory()) {
            throw new RuntimeException("output_exporter: missing point directory '" + relative + "'.");
        }
        if (!new File(dir, "summary.json").isFile()) {
            throw new RuntimeException("output_exporter: missing '" + relative + File.separator + "summary.json'.");
        }
        File log = new File(dir, "run_log.txt");
        if (!log.isFile()) {
            throw new RuntimeException("output_exporter: missing '" + relative + File.separator + "run_log.txt'.");
        }
        pointDir = dir;
        runLog = log;
    }

    private File subDir(File parent, String name) {
        File d = new File(parent, name);
        if (!d.isDirectory() && !d.mkdirs()) {
            throw new RuntimeException("output_exporter: could not create directory '" + rel(d) + "'.");
        }
        return d;
    }

    // ================================================================= lookups (fail loudly)
    // Same calls as run_macro.java. RegionManager.getObject: try/catch covers a throw or a null return.
    private Region region(String name) {
        Object o;
        try {
            o = sim.getRegionManager().getObject(name);
        } catch (RuntimeException e) {
            o = null;
        }
        if (o == null) {
            throw new RuntimeException("output_exporter: missing region '" + name + "'.");
        }
        if (!(o instanceof Region)) {
            throw new RuntimeException("output_exporter: object '" + name + "' is not a Region.");
        }
        return (Region) o;
    }

    private FieldFunction fieldFunction(String name) {
        Object o = sim.getFieldFunctionManager().hasObject(name);
        if (isMissingFieldFunction(o)) {
            throw new RuntimeException("output_exporter: error: missing field function '" + name + "'.");
        }
        if (!(o instanceof FieldFunction)) {
            throw new RuntimeException("output_exporter: object '" + name + "' is not a FieldFunction.");
        }
        return (FieldFunction) o;
    }

    // Measured on 2606 (30.09): FieldFunctionManager.getFunction(name) for a name that does not exist
    // returns an object of class NullFieldFunction, neither null nor an exception. That class is matched
    // by its simple name, not imported; every field function this file reads goes through this test.
    private static boolean isMissingFieldFunction(Object ff) {
        return ff == null || ff.getClass().getSimpleName().equals("NullFieldFunction");
    }

    private Object derivedPart(String name) {
        Object p = sim.getPartManager().hasObject(name);
        if (p == null) {
            throw new RuntimeException("output_exporter: missing derived part '" + name + "'.");
        }
        return p;
    }

    // A part of card.views[].parts by its name: a boundary of card.body.fluid_region, else a Derived
    // Part, else a region, first found in that order. None of them stops the macro with the name.
    private NamedObject viewPart(Region fluid, String name) {
        Object o;
        try {
            o = fluid.getBoundaryManager().getObject(name);
        } catch (RuntimeException e) {
            o = null;
        }
        if (o == null) {
            o = sim.getPartManager().hasObject(name);
        }
        if (o == null) {
            try {
                o = sim.getRegionManager().getObject(name);
            } catch (RuntimeException e) {
                o = null;
            }
        }
        if (o == null) {
            throw new RuntimeException("output_exporter: missing part '" + name + "' (no boundary of region '"
                + fluidRegion + "', Derived Part or region by that name).");
        }
        if (!(o instanceof NamedObject)) {
            throw new RuntimeException("output_exporter: part '" + name + "' is not a NamedObject.");
        }
        return (NamedObject) o;
    }

    private Report report(String name) {
        Report r = sim.getReportManager().getReport(name);
        if (r == null) {
            throw new RuntimeException("output_exporter: missing report '" + name + "'.");
        }
        return r;
    }

    private XyzInternalTable table(String name) {
        Object o = sim.getTableManager().hasTable(name);
        if (o == null) {
            throw new RuntimeException("output_exporter: missing table '" + name + "'.");
        }
        if (!(o instanceof XyzInternalTable)) {
            throw new RuntimeException("output_exporter: table '" + name + "' is not an XyzInternalTable.");
        }
        return (XyzInternalTable) o;
    }

    private Scene scene(String name) {
        Scene sc = sim.getSceneManager().hasScene(name);
        if (sc == null) {
            throw new RuntimeException("output_exporter: missing scene '" + name + "'.");
        }
        return sc;
    }

    // grid_<stem> and section_<stem> (3D) or the grid[1] line probes grid_<stem>_rNN of a 2D case
    // (station_builder); object_audit checks their classes and resolutions.
    private void gridParts(Station st) {
        st.lines = twoD;
        if (!twoD) {
            derivedPart("grid_" + st.stem);
            derivedPart("section_" + st.stem);
            return;
        }
        for (int j = 0; j < st.grid[1]; j++) {
            derivedPart(rowName(st, j));
        }
    }

    // In 2D, section_<stem> of a station is painted as the fluid region (a section of a 2D region holds
    // no data, as a PlaneProbePart extracts none); any other name, and every name in 3D, as it is.
    private String paintedPart(String name) {
        if (twoD) {
            for (int i = 0; i < stations.size(); i++) {
                if (name.equals("section_" + stations.get(i).stem)) {
                    return fluidRegion;
                }
            }
        }
        return name;
    }

    private static final String SUBSTITUTION_REASON = "2D region: section_<stem> holds no data";

    // render.json entry of the parts painted in place of the card's, or "" when none is.
    private String substitutedJson(String[] names) {
        StringBuilder sb = new StringBuilder();
        for (int k = 0; k < names.length; k++) {
            String to = paintedPart(names[k]);
            if (!to.equals(names[k])) {
                sb.append(sb.length() == 0 ? "" : ", ").append("{\"from\": ").append(str(names[k]))
                  .append(", \"to\": ").append(str(to)).append(", \"reason\": ").append(str(SUBSTITUTION_REASON)).append('}');
            }
        }
        return sb.length() == 0 ? "" : "\"part_substituted\": [" + sb + "]";
    }

    // Region.getPhysicsContinuum() and PhysicsContinuum.getModelManager(): TODO(unverified signature),
    // as in station_builder; the Two Dimensional space model matched by its simple class name.
    private boolean isTwoDimensional(Region fluid) {
        if (fluid.getPhysicsContinuum() == null) {
            throw new RuntimeException("output_exporter: region '" + fluidRegion + "' has no physics continuum.");
        }
        for (Object model : fluid.getPhysicsContinuum().getModelManager().getObjects()) {
            if (model != null && model.getClass().getSimpleName().equals("TwoDimensionalModel")) {
                return true;
            }
        }
        return false;
    }

    private static String rowName(Station st, int j) {
        return "grid_" + st.stem + "_r" + (j < 10 ? "0" : "") + j;
    }

    // Every object the exporter touches, before anything is written. A station or a view whose object
    // the .sim does not have stops the macro with the station or the view named.
    private void checkObjects() {
        Region fluid = region(fluidRegion);
        twoD = isTwoDimensional(fluid);
        log("region '" + fluidRegion + "' is " + (twoD ? "2D: line probes grid_<stem>_rNN, section_<stem> painted as the region"
            : "3D"));
        if (!stations.isEmpty()) {
            // The coordinate columns belong to the plane CSVs only.
            for (int i = 0; i < COORD_COLUMNS.length; i++) {
                fieldFunction(COORD_COLUMNS[i]);
            }
        }
        if (caseSummary == null) {
            // Read by the freshness check of run mode only.
            report("cd");
            report("LLM_cell_count");
        }
        for (int i = 0; i < stations.size(); i++) {
            Station st = stations.get(i);
            try {
                gridParts(st);
                table("LLM_table_" + st.stem);
                for (int k = COORD_COLUMNS.length; k < st.columns.length; k++) {
                    fieldFunction(st.columns[k]);
                }
            } catch (RuntimeException e) {
                throw named("station", st.stem, e);
            }
        }
        for (int i = 0; i < views.size(); i++) {
            View v = views.get(i);
            try {
                v.create = sim.getSceneManager().hasScene(v.scene) == null;
                if (v.create) {
                    log("view '" + v.file + "': scene '" + v.scene + "' absent, created before the print");
                } else {
                    Scene sc = scene(v.scene);
                    ScalarDisplayer sd = scalarDisplayer(sc, v.scene, v.displayer);
                    requireShownField(sd, v.displayer, v.field);
                }
                fieldFunction(v.field);
                for (int k = 0; k < v.partNames.length; k++) {
                    viewPart(fluid, paintedPart(v.partNames[k]));
                }
            } catch (RuntimeException e) {
                throw named("view", v.file, e);
            }
        }
        for (int i = 0; i < stations.size(); i++) {
            String f = stations.get(i).imageField;
            if (planeCreate.containsKey(f)) {
                continue;
            }
            try {
                fieldFunction(f);
                boolean create = sim.getSceneManager().hasScene(PLANE_SCENE + f) == null;
                planeCreate.put(f, Boolean.valueOf(create));
                if (create) {
                    if (bodyBoundaries.isEmpty()) {
                        throw new RuntimeException("output_exporter: scene '" + PLANE_SCENE + f + "' is absent and "
                            + CARD_NAME + " body.body_boundaries.names is empty.");
                    }
                    for (int k = 0; k < bodyBoundaries.size(); k++) {
                        viewPart(fluid, bodyBoundaries.get(k));
                    }
                    log("image field '" + f + "': scene '" + PLANE_SCENE + f + "' absent, created before the print");
                } else {
                    Scene plane = scene(PLANE_SCENE + f);
                    planeDisplayer(plane, f);
                    if (!plane.getDisplayerManager().hasDisplayer(PLANE_BODY + f)) {
                        throw new RuntimeException("output_exporter: missing displayer '" + PLANE_BODY + f + "' in scene '"
                            + PLANE_SCENE + f + "'.");
                    }
                }
            } catch (RuntimeException e) {
                throw named("image field", f, e);
            }
        }
        requireUnitD();
        int toCreate = 0;
        for (int i = 0; i < views.size(); i++) {
            toCreate += views.get(i).create ? 1 : 0;
        }
        for (Boolean c : planeCreate.values()) {
            toCreate += c.booleanValue() ? 1 : 0;
        }
        log("objects found: " + stations.size() + " stations, " + views.size() + " views (" + toCreate
            + " scenes to create)");
    }

    // The same failure with the card entry it belongs to in front.
    private static RuntimeException named(String kind, String name, RuntimeException e) {
        String m = String.valueOf(e.getMessage());
        if (m.startsWith("output_exporter: ")) {
            m = m.substring("output_exporter: ".length());
        }
        return new RuntimeException("output_exporter: " + kind + " '" + name + "': " + m);
    }

    // ================================================================= step 1: planes
    private void exportPlanes() {
        if (stations.isEmpty()) {
            return;
        }
        File planesDir = subDir(pointDir, "planes");
        for (int p = 0; p < stations.size(); p++) {
            Station st = stations.get(p);
            String plane = st.stem;
            String name = "LLM_table_" + plane;
            XyzInternalTable t = table(name);

            // Same two settings run_macro's prepare mode gives the table; re-applied, not created.
            t.setRepresentation(sim.getRepresentationManager().getDefaultFvRepresentation());
            if (!t.getExtractVertexData()) {
                t.setExtractVertexData(true);
                log(name + " data on vertices was off, set on");
            }

            File out = new File(planesDir, "plane_" + plane + "_raw.csv");
            try {
                // XyzInternalTable.extract(): signature verified by javac 2606.
                t.extract();
                // XyzInternalTable.export(String path, String separator): signature verified by javac 2606.
                t.export(out.getAbsolutePath(), ",");
            } catch (RuntimeException e) {
                throw new RuntimeException("output_exporter: station '" + plane + "': export of '" + name + "' failed: "
                    + e.getMessage());
            }
            // How the values were taken at the nodes (SPEC 0.19, 3.6), read back after the export:
            // "Data on Vertices" on evaluates the table at the vertices of the grid part, the nodes.
            // TODO(unverified behaviour): on a point set the "vertices" are taken to be the grid nodes, so
            // that on means interpolated to the nodes and off the value of the cell holding each node.
            st.vertexData = t.getExtractVertexData();
            st.rowsWritten = normalisePlaneCsv(out, name, st.columns);
            if (!st.lines) {
                snapToLattice(out, st);
            }
            st.missingInBody = st.lines ? checkLineLattice(out, st) : checkLattice(out, st);
            log("plane " + plane + " rows " + st.rowsWritten + "/" + st.rowsExpected
                + " missing_in_body " + st.missingInBody + " half_width " + (halfWidth == null ? "null" : num(halfWidth.doubleValue())));
        }
    }

    // Rebuilds the lattice from the CSV just written (its comment lines skipped): the unique values of
    // the two in-plane coordinates must be grid[0] and grid[1] in number, origin + i * spacing of the
    // card, and the constant coordinate must be the station's value. A node absent from the CSV is tolerated
    // only inside the body (all three coordinates within card.body.half_width, the plane's constant one
    // included); with no half_width no node is excused. Returns the number of absent nodes inside the body.
    private int checkLattice(File f, Station st) {
        String plane = st.stem;
        int a = st.axes[0];
        int b = st.axes[1];
        int c = st.axes[2];
        List<String> lines = readLines(f);
        Map<Long, Double> valuesA = new TreeMap<Long, Double>();
        Map<Long, Double> valuesB = new TreeMap<Long, Double>();
        Set<String> present = new HashSet<String>();
        double constant = Double.NaN;
        boolean header = true;
        for (int i = 0; i < lines.size(); i++) {
            if (lines.get(i).trim().length() == 0 || lines.get(i).startsWith("#")) {
                continue;
            }
            if (header) {
                header = false;
                continue;
            }
            String[] cells = splitCsv(lines.get(i));
            double va;
            double vb;
            double vc;
            try {
                va = Double.parseDouble(cells[a]);
                vb = Double.parseDouble(cells[b]);
                vc = Double.parseDouble(cells[c]);
            } catch (RuntimeException e) {
                throw new RuntimeException(plane + " lattice incomplete (unreadable coordinates on line "
                    + (i + 1) + " of " + rel(f) + ")");
            }
            long ka = latticeKey(va);
            long kb = latticeKey(vb);
            if (!valuesA.containsKey(Long.valueOf(ka))) {
                valuesA.put(Long.valueOf(ka), Double.valueOf(va));
            }
            if (!valuesB.containsKey(Long.valueOf(kb))) {
                valuesB.put(Long.valueOf(kb), Double.valueOf(vb));
            }
            present.add(ka + ":" + kb);
            if (Double.isNaN(constant)) {
                constant = vc;
            }
        }
        int n1 = valuesA.size();
        int n2 = valuesB.size();
        if (n1 * n2 != st.rowsExpected) {
            throw new RuntimeException(plane + " lattice incomplete (" + st.columns[a] + " x " + st.columns[b]
                + " = " + n1 + " x " + n2 + ", rows_expected " + st.rowsExpected + ")");
        }
        if (n1 != st.grid[0] || n2 != st.grid[1]) {
            throw new RuntimeException(plane + " lattice is " + st.columns[a] + " x " + st.columns[b] + " = " + n1
                + " x " + n2 + ", card grid is [" + st.grid[0] + ", " + st.grid[1] + "]");
        }
        requireCardLattice(plane, st.columns[a], valuesA, st.origin[0], st.spacing);
        requireCardLattice(plane, st.columns[b], valuesB, st.origin[1], st.spacing);
        if (!(Math.abs(constant - st.value) <= COORD_TOL)) {
            throw new RuntimeException(plane + " " + st.columns[c] + " reads " + constant + ", card value is " + st.value);
        }
        int missingInBody = 0;
        for (Map.Entry<Long, Double> ea : valuesA.entrySet()) {
            for (Map.Entry<Long, Double> eb : valuesB.entrySet()) {
                if (present.contains(ea.getKey() + ":" + eb.getKey())) {
                    continue;
                }
                double[] xyz = new double[3];
                xyz[a] = ea.getValue().doubleValue();
                xyz[b] = eb.getValue().doubleValue();
                xyz[c] = constant;
                if (!insideBody(xyz)) {
                    throw new RuntimeException(plane + " missing node (" + xyz[0] + "," + xyz[1] + "," + xyz[2] + ")"
                        + (halfWidth == null ? ", card.body.half_width absent" : ""));
                }
                missingInBody++;
            }
        }
        return missingInBody;
    }

    // 2D: the grid[0] x grid[1] lattice is the card's (origin + i * spacing), and every row of the CSV must
    // sit on one of its nodes, once, at the station's value. A node absent from the CSV (a line probe drops
    // the points inside the body) is tolerated only inside the body, with the test of the 3D lattice;
    // outside it fails with its coordinates. Returns the number of absent nodes inside the body.
    private int checkLineLattice(File f, Station st) {
        String plane = st.stem;
        int a = st.axes[0];
        int b = st.axes[1];
        int c = st.axes[2];
        boolean[][] present = new boolean[st.grid[0]][st.grid[1]];
        List<String> lines = readLines(f);
        boolean header = true;
        for (int i = 0; i < lines.size(); i++) {
            if (lines.get(i).trim().length() == 0 || lines.get(i).startsWith("#")) {
                continue;
            }
            if (header) {
                header = false;
                continue;
            }
            String[] cells = splitCsv(lines.get(i));
            double[] xyz = new double[3];
            try {
                xyz[a] = Double.parseDouble(cells[a]);
                xyz[b] = Double.parseDouble(cells[b]);
                xyz[c] = Double.parseDouble(cells[c]);
            } catch (RuntimeException e) {
                throw new RuntimeException(plane + " lattice incomplete (unreadable coordinates on line "
                    + (i + 1) + " of " + rel(f) + ")");
            }
            long ia = Math.round((xyz[a] - st.origin[0]) / st.spacing);
            long ib = Math.round((xyz[b] - st.origin[1]) / st.spacing);
            if (ia < 0 || ia >= st.grid[0] || ib < 0 || ib >= st.grid[1]
                    || !(Math.abs(xyz[a] - (st.origin[0] + ia * st.spacing)) <= COORD_TOL)
                    || !(Math.abs(xyz[b] - (st.origin[1] + ib * st.spacing)) <= COORD_TOL)
                    || !(Math.abs(xyz[c] - st.value) <= COORD_TOL)) {
                throw new RuntimeException(plane + " node (" + xyz[0] + "," + xyz[1] + "," + xyz[2] + ") on line "
                    + (i + 1) + " of " + rel(f) + " is off the card lattice");
            }
            if (present[(int) ia][(int) ib]) {
                throw new RuntimeException(plane + " node (" + xyz[0] + "," + xyz[1] + "," + xyz[2] + ") twice in " + rel(f));
            }
            present[(int) ia][(int) ib] = true;
        }
        int missingInBody = 0;
        for (int ia = 0; ia < st.grid[0]; ia++) {
            for (int ib = 0; ib < st.grid[1]; ib++) {
                if (present[ia][ib]) {
                    continue;
                }
                double[] xyz = new double[3];
                xyz[a] = st.origin[0] + ia * st.spacing;
                xyz[b] = st.origin[1] + ib * st.spacing;
                xyz[c] = st.value;
                if (!insideBody(xyz)) {
                    throw new RuntimeException(plane + " missing node (" + xyz[0] + "," + xyz[1] + "," + xyz[2] + ")"
                        + (halfWidth == null ? ", card.body.half_width absent" : ""));
                }
                missingInBody++;
            }
        }
        return missingInBody;
    }

    // The sorted unique values of one in-plane coordinate against origin + i * spacing of the card.
    private static void requireCardLattice(String plane, String column, Map<Long, Double> values, double origin,
            double spacing) {
        int i = 0;
        for (Double v : values.values()) {
            double expected = origin + i * spacing;
            if (!(Math.abs(v.doubleValue() - expected) <= COORD_TOL)) {
                throw new RuntimeException(plane + " " + column + " node " + i + " reads " + v + ", card origin "
                    + origin + " and spacing " + spacing + " give " + expected);
            }
            i++;
        }
    }

    // With a length parameter other than 1 m (D = 7.2 mm in a card proposed from a probe), the probe's node
    // noise is divided by D in x_D = Position/D and can split one lattice value at COORD_TOL. Then each
    // in-plane coordinate within SNAP_FRACTION * spacing of its card node, and the constant one within it of
    // the station value, is written as that node; anything farther is left for checkLattice to reject.
    // With D = 1 m the CSV is left as exported.
    private static final double SNAP_FRACTION = 1.0e-3;

    private void snapToLattice(File f, Station st) {
        if (!cameraScaleResolved) {
            requireUnitD();
        }
        if (Math.abs(cameraScale - 1.0) <= 1.0e-12) {
            return;
        }
        double tol = SNAP_FRACTION * st.spacing;
        List<String> lines = readLines(f);
        StringBuilder sb = new StringBuilder();
        boolean headerSeen = false;
        int snapped = 0;
        double maxDev = 0.0;
        for (int i = 0; i < lines.size(); i++) {
            String line = lines.get(i);
            boolean passThrough = line.trim().length() == 0 || line.startsWith("#") || !headerSeen;
            if (passThrough) {
                if (!(line.trim().length() == 0 || line.startsWith("#"))) {
                    headerSeen = true;
                }
                sb.append(line).append('\n');
                continue;
            }
            String[] cells = splitCsv(line);
            for (int k = 0; k < 3; k++) {
                int col = st.axes[k];
                double v;
                try {
                    v = Double.parseDouble(cells[col]);
                } catch (RuntimeException e) {
                    continue;
                }
                BigDecimal target = k < 2
                    ? BigDecimal.valueOf(st.origin[k]).add(BigDecimal.valueOf(st.spacing)
                        .multiply(BigDecimal.valueOf(Math.round((v - st.origin[k]) / st.spacing))))
                    : BigDecimal.valueOf(st.value);
                double dev = Math.abs(v - target.doubleValue());
                if (dev > 0.0 && dev <= tol) {
                    cells[col] = target.stripTrailingZeros().toPlainString();
                    snapped++;
                    maxDev = Math.max(maxDev, dev);
                }
            }
            sb.append(String.join(",", cells)).append('\n');
        }
        writeTextFile(f, sb.toString());
        log(st.stem + " lattice: " + snapped + " coordinates snapped to the card nodes (D = " + cameraScale
            + " m), max deviation " + maxDev);
    }

    private static long latticeKey(double v) {
        return Math.round(v / COORD_TOL);
    }

    private boolean insideBody(double[] xyz) {
        if (halfWidth == null) {
            return false;
        }
        for (int k = 0; k < xyz.length; k++) {
            if (!(Math.abs(xyz[k]) <= halfWidth.doubleValue() + COORD_TOL)) {
                return false;
            }
        }
        return true;
    }

    // Rewrites the solver's CSV in place with the station's columns (x_D, y_D, z_D, then its fields) as
    // header and order; values are copied verbatim, with no comment line (the assembler writes the
    // formation header from card.json). Returns the number of data rows.
    // TODO(unverified behaviour): the header text XyzInternalTable.export writes is not documented in
    // either source. A column is matched when its header, stripped of quotes and of any unit suffix
    // in "(...)" or "[...]", equals the field function name. No match or two matches throws with the
    // header found, so the first real run shows the format.
    private int normalisePlaneCsv(File f, String tableName, String[] csvColumns) {
        List<String> lines = readLines(f);
        int h = 0;
        while (h < lines.size() && lines.get(h).trim().length() == 0) {
            h++;
        }
        if (h >= lines.size()) {
            throw new RuntimeException("output_exporter: " + rel(f) + " from '" + tableName + "' is empty.");
        }
        String[] header = splitCsv(lines.get(h));
        int[] col = new int[csvColumns.length];
        for (int k = 0; k < csvColumns.length; k++) {
            col[k] = -1;
            for (int j = 0; j < header.length; j++) {
                if (csvColumns[k].equals(headerName(header[j]))) {
                    if (col[k] >= 0) {
                        throw new RuntimeException("output_exporter: " + rel(f) + ": two columns match '"
                            + csvColumns[k] + "'; header is: " + lines.get(h));
                    }
                    col[k] = j;
                }
            }
            if (col[k] < 0) {
                throw new RuntimeException("output_exporter: " + rel(f) + ": no column for '"
                    + csvColumns[k] + "'; header is: " + lines.get(h));
            }
        }

        StringBuilder sb = new StringBuilder();
        for (int k = 0; k < csvColumns.length; k++) {
            sb.append(k == 0 ? "" : ",").append(csvColumns[k]);
        }
        sb.append('\n');
        int rows = 0;
        for (int i = h + 1; i < lines.size(); i++) {
            String ln = lines.get(i);
            if (ln.trim().length() == 0) {
                continue;
            }
            String[] cells = splitCsv(ln);
            if (cells.length != header.length) {
                throw new RuntimeException("output_exporter: " + rel(f) + " line " + (i + 1) + " has "
                    + cells.length + " fields, header has " + header.length + ".");
            }
            for (int k = 0; k < col.length; k++) {
                sb.append(k == 0 ? "" : ",").append(cells[col[k]]);
            }
            sb.append('\n');
            rows++;
        }
        writeTextFile(f, sb.toString());
        return rows;
    }

    private static String[] splitCsv(String line) {
        String[] parts = line.split(",", -1);
        for (int i = 0; i < parts.length; i++) {
            String s = parts[i].trim();
            if (s.length() >= 2 && s.charAt(0) == '"' && s.charAt(s.length() - 1) == '"') {
                s = s.substring(1, s.length() - 1).trim();
            }
            parts[i] = s;
        }
        return parts;
    }

    private static String headerName(String cell) {
        String s = cell;
        int cut = s.length();
        int paren = s.indexOf('(');
        int bracket = s.indexOf('[');
        if (paren >= 0 && paren < cut) {
            cut = paren;
        }
        if (bracket >= 0 && bracket < cut) {
            cut = bracket;
        }
        return s.substring(0, cut).trim();
    }

    // ================================================================= step 2: views
    // One image per card.views entry, views/<file>. The camera of the card is set, the plate title gets the
    // numbers of summary.json; the displayer is set to the card's parts, range and colormap, read back
    // and the macro stops naming the view if any of them does not take.
    // Returns the "views" array of render.json.
    private String exportViews() {
        File viewsDir = subDir(pointDir, "views");
        StringBuilder viewsJson = new StringBuilder();
        for (int i = 0; i < views.size(); i++) {
            View v = views.get(i);
            if (v.create) {
                createViewScene(v);
            }
            Scene sc = scene(v.scene);
            ScalarDisplayer sd = scalarDisplayer(sc, v.scene, v.displayer);
            showOnlyParts(sd, v);
            applyCardColorbar(sd, "view '" + v.file + "'", v.range);
            applyViewOptions(sc, sd, v);
            setCamera(sc, v.scene, v.camera);
            prepareFieldScene(sc, v.scene, sd);
            File out = new File(viewsDir, v.file);
            List<String> groups = viewTitleGroups(v);
            CapsulePlate plate = printPlate(sc, v.scene, "view '" + v.file + "'", VIEW_ASPECT, groups, v.field,
                v.range[0], v.range[1], out, false);
            String camera = cameraJson(sc, v.scene);
            viewsJson.append("    {\"file\": ").append(str("views/" + v.file)).append(", \"scene\": ").append(str(v.scene))
              .append(", \"displayer\": ").append(str(v.displayer)).append(", \"field\": ").append(str(v.field))
              .append(", \"part\": ").append(str(v.parts)).append(",\n");
            viewsJson.append("      \"camera\": ").append(camera).append(",\n");
            viewsJson.append("      \"colorbar\": ").append(colorbarJson(sd, v.displayer))
              .append(", \"background\": ").append(str(CapsulePlate.BACKGROUND_HEX)).append(",\n");
            viewsJson.append("      \"title\": ").append(str(plate.titleText()));
            if (v.formation != null) {
                viewsJson.append(", \"formation\": ").append(str(v.formation));
            }
            String substituted = substitutedJson(v.partNames);
            if (substituted.length() > 0) {
                viewsJson.append(", ").append(substituted);
            }
            if (v.question != null) {
                viewsJson.append(", \"question\": ").append(str(v.question));
            }
            viewsJson.append(",\n");
            if (v.levels != null || v.fillNode || v.axes != null) {
                StringBuilder opts = new StringBuilder();
                if (v.levels != null) {
                    opts.append("\"levels\": ").append(v.levels);
                }
                if (v.fillNode) {
                    opts.append(opts.length() > 0 ? ", " : "").append("\"fill\": \"node\"");
                }
                if (v.axes != null) {
                    opts.append(opts.length() > 0 ? ", " : "").append("\"axes\": ").append(v.axes);
                }
                viewsJson.append("      ").append(opts).append(",\n");
            }
            viewsJson.append("      \"plate\": ").append(plateJson(plate)).append(",\n");
            viewsJson.append("      \"export\": {\"call\": ").append(str(printCall(plate))).append("}}")
              .append(i == views.size() - 1 ? "\n" : ",\n");
            log(rel(out) + " " + plate.width + "x" + plate.height + " bytes=" + out.length() + " camera " + camera);
        }
        return viewsJson.toString();
    }

    // The optional keys of a card view, applied when present. Levels are read back; the fill mode is
    // logged (its getter returns an int); axes has no verified getter and is written as asked. Calls recorded in 2606: Legend.setLevels(int),
    // ScalarDisplayer.setFillMode(ScalarFillMode.NODE_FILLED), Scene.setAxesVisible(boolean).
    private void applyViewOptions(Scene sc, ScalarDisplayer sd, View v) {
        if (v.levels != null) {
            Legend legend = sd.getLegend();
            legend.setLevels(v.levels.intValue());
            Object read = integerOrUnexpected(legend.getLevels());
            if (!(read instanceof Long) || ((Long) read).longValue() != v.levels.longValue()) {
                throw new RuntimeException("output_exporter: view '" + v.file + "': legend levels read back "
                    + (read instanceof Long ? read.toString() : ((Unexpected) read).text) + ", card asks " + v.levels + ".");
            }
        }
        if (v.fillNode) {
            sd.setFillMode(ScalarFillMode.NODE_FILLED);
            // getFillMode() returns an int in 2606, not the enum, so the value is logged, not compared.
            log("view " + v.file + ": fill mode set to NODE_FILLED, reads back " + sd.getFillMode());
        }
        if (v.axes != null && v.axes.booleanValue()) {
            // SPEC 3.3: nothing is drawn over the field; prepareFieldScene hides the triad anyway.
            log("view " + v.file + ": card asks axes true, not drawn (SPEC 3.3: the orientation goes in the title)");
        }
    }

    // Title of a view (SPEC 3.3 B), one group per line: case, regime and camera with its orientation;
    // field; range; how the values were formed. An absent orientation or regime kind is left out.
    private List<String> viewTitleGroups(View v) {
        List<String> g = new ArrayList<String>();
        g.add(caseGroup() + ", view " + v.stem + (v.orientation != null ? ", " + v.orientation : ""));
        g.add(v.field);
        g.add("fixed range " + v.rangeText + ", clamped");
        g.add(v.formation != null ? v.formation : formationGroup());
        return g;
    }

    // SPEC 3.3 v2: a field image carries no grey bar. Planes and views use card.body.colormap, so a
    // grayscale one stops the macro before anything is drawn.
    private void requireNoGrayscaleField() {
        if ((!stations.isEmpty() || !views.isEmpty()) && CapsulePlate.GRAYSCALE.equals(colormap)) {
            throw new RuntimeException("output_exporter: card.body.colormap is '" + colormap + "' and the card has "
                + stations.size() + " plane(s) and " + views.size() + " view(s): SPEC 3.3 v2 allows no grayscale bar in "
                + "field images; choose another colormap.");
        }
    }

    // Title of a plane image (SPEC 3.3 B): as a view, with the plane, the side it is seen from and the
    // orientation read off the fitted camera, and the range as the displayer reads it.
    private List<String> planeTitleGroups(Station st, String f, String seen, double lo, double hi) {
        List<String> g = new ArrayList<String>();
        g.add(caseGroup() + ", plane " + st.stem + " " + seen);
        g.add(f);
        g.add("range " + CapsulePlate.tick(lo) + " to " + CapsulePlate.tick(hi));
        g.add(formationGroup());
        return g;
    }

    // capsule_<alias> first, as the folder of the capsule is named, then the regime: SPEC 3.3 B (case, regime,
    // plane or camera and orientation). The group value is in summary.json, and in most aliases.
    private String caseGroup() {
        return "capsule_" + alias + (regimeKind != null ? ", " + regimeKind : "");
    }

    // With run mode's summary.json: its status and iteration. With the case macro's:
    // card.body.formation.fields, as written.
    private String formationGroup() {
        return caseSummary != null ? formationFields : status + ", snapshot at iteration " + iterations;
    }

    // A view whose scene the .sim lacks, built as t7/output_exporter.exportBodyView does: createScalarScene
    // as a statement, the new scene found by comparing scene names before and after, renamed view_<s>;
    // "Scalar 1" renamed disp_<s>, shown field, fill mode and clip; "Outline 1" hidden.
    // Parts, range, colormap, camera and
    // field-only scene are then applied by exportViews like for a scene that was there. Not saved.
    private void createViewScene(View v) {
        Set<String> before = sceneNames();
        sim.getSceneManager().createScalarScene("Scalar Scene", "Outline", "Scalar", null);
        Scene sc = null;
        for (Object o : sim.getSceneManager().getObjects()) {
            if (o instanceof Scene && !before.contains(((Scene) o).getPresentationName())) {
                if (sc != null) {
                    throw new RuntimeException("output_exporter: view '" + v.file + "': more than one new scene after "
                        + "createScalarScene: '" + sc.getPresentationName() + "', '" + ((Scene) o).getPresentationName() + "'.");
                }
                sc = (Scene) o;
            }
        }
        if (sc == null) {
            throw new RuntimeException("output_exporter: view '" + v.file + "': no new scene found after createScalarScene.");
        }
        sc.setPresentationName(v.scene);
        sc.resetCamera();

        ScalarDisplayer sd = scalarDisplayer(sc, v.scene, NEW_SCALAR);
        sd.setPresentationName(v.displayer);
        sd.setFillMode(ScalarFillMode.NODE_FILLED); // Smooth Filled
        // The function goes first: changing it resets a manual range.
        sd.getScalarDisplayQuantity().setFieldFunction(fieldFunction(v.field));
        sd.getScalarDisplayQuantity().setClip(ClipMode.NONE);
        requireShownField(sd, v.displayer, v.field);
        if (!sc.getDisplayerManager().hasDisplayer(NEW_OUTLINE)) {
            throw new RuntimeException("output_exporter: view '" + v.file + "': missing displayer '" + NEW_OUTLINE
                + "' in scene '" + v.scene + "'.");
        }
        Object outline = sc.getDisplayerManager().getObject(NEW_OUTLINE);
        if (!(outline instanceof PartDisplayer)) {
            throw new RuntimeException("output_exporter: view '" + v.file + "': displayer '" + NEW_OUTLINE
                + "' in scene '" + v.scene + "' is not a PartDisplayer.");
        }
        ((PartDisplayer) outline).setVisibilityOverrideMode(DisplayerVisibilityOverride.HIDE_ALL_PARTS);
        log("view '" + v.file + "': transient scene " + v.scene + " created (not saved)");
    }

    private Set<String> sceneNames() {
        Set<String> names = new HashSet<String>();
        for (Object o : sim.getSceneManager().getObjects()) {
            if (o instanceof Scene) {
                names.add(((Scene) o).getPresentationName());
            }
        }
        return names;
    }

    private static String printCall(CapsulePlate plate) {
        return "printAndWait(field, " + VIEW_MAGNIFICATION + ", " + plate.fieldWidth + ", " + plate.fieldHeight
            + "), composed to " + plate.width + "x" + plate.height + " by CapsulePlate.render";
    }

    // Range (if the card gives one) and colormap of the card on a displayer, each written only if the
    // value read differs and then read back, with the calls of run_macro.fixDisplayRange and
    // run_macro.applyLegendDeclared: the automatic range is switched off before the range is set.
    // Set before every print and never saved, like the field-only scene.
    // TODO(unverified signature): ScalarDisplayQuantity.getAutoRange()/setAutoRange(AutoRangeMode),
    // getRange()/setRange(DoubleVector), as marked in run_macro.java.
    private void applyCardColorbar(ScalarDisplayer sd, String where, double[] range) {
        if (range != null) {
            Object auto = sd.getScalarDisplayQuantity().getAutoRange();
            if (!AutoRangeMode.NONE.equals(auto)) {
                sd.getScalarDisplayQuantity().setAutoRange(AutoRangeMode.NONE);
            }
            Object read = vector(sd.getScalarDisplayQuantity().getRange(), 2);
            if (!(read instanceof double[]) || !near((double[]) read, range)) {
                sd.getScalarDisplayQuantity().setRange(new DoubleVector(range));
                read = vector(sd.getScalarDisplayQuantity().getRange(), 2);
            }
            if (!(read instanceof double[]) || !near((double[]) read, range)) {
                throw new RuntimeException("output_exporter: " + where + ": displayer range reads back "
                    + (read instanceof double[] ? Arrays.toString((double[]) read) : ((Unexpected) read).text)
                    + ", card asks " + Arrays.toString(range) + ".");
            }
        }
        Legend legend = sd.getLegend();
        LookupTable lut = lookupTable(colormap);
        if (!lut.equals(legend.getLookupTable())) { // getter of a recorded setter
            legend.setLookupTable(lut);
        }
        Object map = colormapRead(legend);
        if (!colormap.equals(map)) {
            throw new RuntimeException("output_exporter: " + where + ": legend colormap reads back '"
                + (map instanceof String ? (String) map : ((Unexpected) map).text) + "', card.body.colormap is '"
                + colormap + "'.");
        }
    }

    // card.body.colormap as a lookup table of the .sim. viridis, cividis, inferno and magma, when no table
    // has that name, are imported from colormaps/<name>.colormap with the calls recorded in the 2606 GUI
    // (importLookupTables(resolvePath(..)), the new table cast to UserLookupTable, setPresentationName).
    // The import may name the table "<name> 2", so the new one is found by comparing the names before and
    // after and renamed <name>. Like the scenes created here, it is never saved.
    private void ensureColormap() {
        LookupTableManager mgr = sim.get(LookupTableManager.class);
        Set<String> before = lookupTableNames(mgr);
        if (!IMPORTABLE_COLORMAPS.contains(colormap) || before.contains(colormap)) {
            lookupTable(colormap);
            log("colormap '" + colormap + "': table of the .sim, not imported");
            return;
        }
        String rel = COLORMAP_DIR + "/" + colormap + ".colormap";
        // TODO(unverified signature): StarMacro.resolvePath(String) returning String (the recording passes
        // its result straight to importLookupTables); a relative path resolves against the macro's directory.
        String path = resolvePath(rel);
        String from = "macro_directory";
        if (path == null || !new File(path).isFile()) {
            File f = new File(sessionBase, COLORMAP_DIR + File.separator + colormap + ".colormap");
            if (!f.isFile()) {
                throw new RuntimeException("output_exporter: card.body.colormap '" + colormap + "' is no lookup table "
                    + "of the .sim and '" + rel + "' is neither next to the macro nor in the session directory.");
            }
            path = resolvePath(f.getPath());
            from = "session_directory";
        }
        mgr.importLookupTables(path);
        UserLookupTable created = null;
        // TODO(unverified signature): LookupTableManager.getObjects(), as lookupTableNames.
        for (Object o : mgr.getObjects()) {
            if (o instanceof NamedObject && !before.contains(((NamedObject) o).getPresentationName())) {
                if (created != null || !(o instanceof UserLookupTable)) {
                    throw new RuntimeException("output_exporter: importing '" + rel + "' left a new table '"
                        + ((NamedObject) o).getPresentationName() + "' "
                        + (created != null ? "besides '" + created.getPresentationName() + "'." : "that is not a UserLookupTable."));
                }
                created = (UserLookupTable) o;
            }
        }
        if (created == null) {
            throw new RuntimeException("output_exporter: importing '" + rel + "' added no lookup table.");
        }
        String importedAs = created.getPresentationName();
        if (!colormap.equals(importedAs)) {
            created.setPresentationName(colormap);
        }
        if (lookupTable(colormap) != created) {
            throw new RuntimeException("output_exporter: lookup table '" + colormap + "' does not read back as the one "
                + "imported from '" + rel + "' (imported as '" + importedAs + "').");
        }
        colormapImported = true;
        colormapFrom = from;
        log("colormap '" + colormap + "': imported from " + rel + " (" + from.replace('_', ' ') + ")"
            + (colormap.equals(importedAs) ? "" : " as '" + importedAs + "', renamed '" + colormap + "'") + " (not saved)");
    }

    // TODO(unverified signature): LookupTableManager.getObjects() -- the managers of scenes and models are
    // iterated the same way in this file; this one is not in a compiled source.
    private Set<String> lookupTableNames(LookupTableManager mgr) {
        Set<String> names = new HashSet<String>();
        for (Object o : mgr.getObjects()) {
            if (o instanceof NamedObject) {
                names.add(((NamedObject) o).getPresentationName());
            }
        }
        return names;
    }

    // render.json entry of the table applied to every displayer.
    private String colormapJson() {
        return "{\"table\": " + str(colormap) + ", \"imported\": " + colormapImported + ", \"from\": "
            + (colormapFrom == null ? "null" : str(colormapFrom)) + "}";
    }

    // The predefined table by its name, looked up as run_macro.colorBarLookupTable does; absent throws
    // with the name.
    private LookupTable lookupTable(String name) {
        Object o = sim.get(LookupTableManager.class).getObject(name);
        if (!(o instanceof LookupTable)) {
            throw new RuntimeException("output_exporter: lookup table '" + name + "' read as "
                + (o == null ? "null" : o.getClass().getName()) + ", not a LookupTable.");
        }
        return (LookupTable) o;
    }

    // ================================================================= step 3: plane images
    // One image per station in card order, showing the station's image field: LLM_disp_plane_<f> of
    // scene LLM_plane_<f> is pointed at section_<stem>, the camera is fitted to the grid (fitPlane), the
    // plate is printed to planes/plane_<stem>.png (printPlate). A scene the .sim lacks is created
    // first (createPlaneScene). The camera is read back after each render; the cameras, the colorbar,
    // the titles, the field and the scene of each plane and the views go to render.json for session C.
    private void exportPlaneImages(String viewsJson) {
        File planesDir = stations.isEmpty() ? null : subDir(pointDir, "planes");
        Set<String> ready = new HashSet<String>();

        StringBuilder planesJson = new StringBuilder();
        for (int p = 0; p < stations.size(); p++) {
            Station st = stations.get(p);
            String plane = st.stem;
            String f = st.imageField;
            String sceneName = PLANE_SCENE + f;
            if (planeCreate.get(f).booleanValue() && !ready.contains(f)) {
                createPlaneScene(f);
            }
            Scene sc = scene(sceneName);
            ScalarDisplayer sd = planeDisplayer(sc, f);
            if (ready.add(f)) {
                applyCardColorbar(sd, "scene '" + sceneName + "'", null);
            }
            showOnlySection(sd, plane);
            PlaneFit fit = fitPlane(st);
            setCamera(sc, sceneName, fit.camera);
            prepareFieldScene(sc, sceneName, sd);
            double[] range = displayedRange(sd, PLANE_DISP + f);
            List<String> groups = planeTitleGroups(st, f, fit.seen, range[0], range[1]);

            File out = new File(planesDir, "plane_" + plane + ".png");
            CapsulePlate plate = printPlate(sc, sceneName, "station '" + plane + "'", fit.aspect, groups, f,
                range[0], range[1], out, true);

            String camera = cameraJson(sc, sceneName + " " + plane);
            // SPEC 0.19: how the values of planes/ were taken, from "Data on Vertices" of the table as read.
            String values = st.vertexData ? "interpolated" : "cell";
            String valuesText = st.vertexData ? "values interpolated to the nodes" : "values of the cell holding each node";
            planesJson.append("    ").append(str(plane)).append(": {\"file\": ").append(str("planes/plane_" + plane + ".png"))
              .append(", \"part\": ").append(str("section_" + plane)).append(", \"scene\": ").append(str(sceneName))
              .append(", \"displayer\": ").append(str(PLANE_DISP + f)).append(", \"field\": ").append(str(f)).append(",\n");
            planesJson.append("      \"values\": ").append(str(values)).append(", \"values_text\": ").append(str(valuesText)).append(",\n");
            planesJson.append("      \"camera\": ").append(camera).append(",\n");
            planesJson.append("      \"colorbar\": ").append(colorbarJson(sd, PLANE_DISP + f))
              .append(", \"background\": ").append(str(CapsulePlate.BACKGROUND_HEX)).append(",\n");
            planesJson.append("      \"plate\": ").append(plateJson(plate)).append(",\n");
            planesJson.append("      \"export\": {\"call\": ").append(str(printCall(plate))).append("},\n");
            String substituted = substitutedJson(new String[] { "section_" + plane });
            planesJson.append("      \"title\": ").append(str(plate.titleText()))
              .append(substituted.length() > 0 ? ", " + substituted : "").append("}")
              .append(p == stations.size() - 1 ? "\n" : ",\n");
            log(rel(out) + " " + plate.width + "x" + plate.height + " bytes=" + out.length() + " values " + values
                + " camera " + camera);
        }

        StringBuilder sb = new StringBuilder();
        sb.append("{\n");
        sb.append("  \"export\": {\"call\": \"printAndWait of the field band, then CapsulePlate.render (see each entry)\"},\n");
        sb.append("  \"layout\": ").append(layoutJson()).append(",\n");
        sb.append("  \"colormap\": ").append(colormapJson()).append(",\n");
        sb.append("  \"planes\": {\n").append(planesJson).append("  },\n");
        sb.append("  \"views\": [\n").append(viewsJson).append("  ],\n");
        sb.append("  \"half_width\": ").append(halfWidth == null ? "null" : num(halfWidth.doubleValue())).append(",\n");
        sb.append("  \"written_by\": \"output_exporter\"\n");
        sb.append("}\n");
        File render = new File(pointDir, "render.json");
        writeTextFile(render, sb.toString());
        log(rel(render) + " written");
    }

    // A plane scene the .sim lacks, built like createViewScene: createScalarScene as a statement, the new
    // scene found by comparing scene names before and after, renamed LLM_plane_<f>; "Scalar 1" renamed
    // LLM_disp_plane_<f> with the field shown; "Outline 1" renamed LLM_body_plane_<f> and pointed at
    // card.body.body_boundaries.
    // Parts of the section, camera, colormap and field-only scene are applied by exportPlaneImages.
    // Not saved.
    private void createPlaneScene(String f) {
        String sceneName = PLANE_SCENE + f;
        Set<String> before = sceneNames();
        sim.getSceneManager().createScalarScene("Scalar Scene", "Outline", "Scalar", null);
        Scene sc = null;
        for (Object o : sim.getSceneManager().getObjects()) {
            if (o instanceof Scene && !before.contains(((Scene) o).getPresentationName())) {
                if (sc != null) {
                    throw new RuntimeException("output_exporter: image field '" + f + "': more than one new scene after "
                        + "createScalarScene: '" + sc.getPresentationName() + "', '" + ((Scene) o).getPresentationName() + "'.");
                }
                sc = (Scene) o;
            }
        }
        if (sc == null) {
            throw new RuntimeException("output_exporter: image field '" + f + "': no new scene found after createScalarScene.");
        }
        sc.setPresentationName(sceneName);
        sc.resetCamera();

        ScalarDisplayer sd = scalarDisplayer(sc, sceneName, NEW_SCALAR);
        sd.setPresentationName(PLANE_DISP + f);
        sd.setFillMode(ScalarFillMode.NODE_FILLED); // Smooth Filled
        // The function goes first: changing it resets a manual range.
        sd.getScalarDisplayQuantity().setFieldFunction(fieldFunction(f));
        sd.getScalarDisplayQuantity().setClip(ClipMode.NONE);
        requireShownField(sd, PLANE_DISP + f, f);
        if (!sc.getDisplayerManager().hasDisplayer(NEW_OUTLINE)) {
            throw new RuntimeException("output_exporter: image field '" + f + "': missing displayer '" + NEW_OUTLINE
                + "' in scene '" + sceneName + "'.");
        }
        Object outline = sc.getDisplayerManager().getObject(NEW_OUTLINE);
        if (!(outline instanceof PartDisplayer)) {
            throw new RuntimeException("output_exporter: image field '" + f + "': displayer '" + NEW_OUTLINE
                + "' in scene '" + sceneName + "' is not a PartDisplayer.");
        }
        PartDisplayer body = (PartDisplayer) outline;
        body.setPresentationName(PLANE_BODY + f);
        Region fluid = region(fluidRegion);
        NamedObject[] parts = new NamedObject[bodyBoundaries.size()];
        for (int k = 0; k < parts.length; k++) {
            parts[k] = viewPart(fluid, bodyBoundaries.get(k));
        }
        // TODO(unverified signature): PartDisplayer.getInputParts() with setQuery(null) and setObjects(NamedObject[]),
        // the same pair as on ScalarDisplayer.
        body.getInputParts().setQuery(null);
        body.getInputParts().setObjects(parts);
        log("image field '" + f + "': transient scene " + sceneName + " created (not saved)");
    }

    private ScalarDisplayer planeDisplayer(Scene sc, String f) {
        ScalarDisplayer sd = scalarDisplayer(sc, PLANE_SCENE + f, PLANE_DISP + f);
        requireShownField(sd, PLANE_DISP + f, f);
        return sd;
    }

    private void requireShownField(ScalarDisplayer sd, String dispName, String field) {
        Object ff = sd.getScalarDisplayQuantity().getFieldFunction(); // getter of a verified setter
        if (isMissingFieldFunction(ff)) {
            throw new RuntimeException("output_exporter: error: displayer '" + dispName
                + "' shows a missing field function, expected '" + field + "'.");
        }
        String ffName = ff instanceof FieldFunction ? ((FieldFunction) ff).getPresentationName() : String.valueOf(ff);
        if (!field.equals(ffName)) {
            throw new RuntimeException("output_exporter: displayer '" + dispName + "' shows '" + ffName
                + "', expected '" + field + "'.");
        }
    }

    private ScalarDisplayer scalarDisplayer(Scene sc, String sceneName, String dispName) {
        if (!sc.getDisplayerManager().hasDisplayer(dispName)) {
            throw new RuntimeException("output_exporter: missing displayer '" + dispName + "' in scene '"
                + sceneName + "'.");
        }
        Object d = sc.getDisplayerManager().getObject(dispName);
        if (!(d instanceof ScalarDisplayer)) {
            throw new RuntimeException("output_exporter: displayer '" + dispName + "' is not a ScalarDisplayer.");
        }
        return (ScalarDisplayer) d;
    }

    // ---- SPEC 3.3: the scene prints the field alone (no title, no legend, no axis triad, background
    // #f2f2f2); title band and colorbar band are composed around it by CapsulePlate.

    // Camera of a plane image fitted to the station's grid. The card's camera gives the side the plane
    // is seen from (sign of position - focal along the normal) and which in-plane axis is up (the one
    // with the larger |view_up| component, with its sign); the focal point goes to the grid centre, the
    // camera onto the normal at the card's distance, and the parallel scale to half the vertical extent,
    // so the field band fills the grid and its pixel size follows the field.
    // ParallelScale is half the viewport height in model units (seen on 2606, 05.12.2026: Sandia D
    // and NACA 0012 printed with clean edges). A wrong convention leaves a background frame round the field;
    // printPlate checks the edges and throws.
    private static final class PlaneFit {
        Camera camera;
        double aspect; // horizontal extent / vertical extent
        String seen; // "seen from +z, x right, y up"
    }

    private static final String[] AXIS = { "x", "y", "z" };

    private PlaneFit fitPlane(Station st) {
        Camera c = st.camera;
        int a0 = st.axes[0];
        int a1 = st.axes[1];
        int n = st.axes[2];
        double[] dir = new double[3];
        double dist = 0.0;
        for (int i = 0; i < 3; i++) {
            dir[i] = c.position[i] - c.focal[i];
            dist += dir[i] * dir[i];
        }
        dist = Math.sqrt(dist);
        if (dist == 0.0 || dir[n] == 0.0) {
            throw new RuntimeException("output_exporter: station '" + st.stem + "': card camera does not look at the "
                + "plane (position - focal has no " + AXIS[n] + " component).");
        }
        int v = Math.abs(c.viewUp[a1]) >= Math.abs(c.viewUp[a0]) ? a1 : a0;
        int h = v == a1 ? a0 : a1;
        if (c.viewUp[v] == 0.0) {
            throw new RuntimeException("output_exporter: station '" + st.stem + "': card view_up has no in-plane component.");
        }
        double ext0 = (st.grid[0] - 1) * st.spacing;
        double ext1 = (st.grid[1] - 1) * st.spacing;
        if (!(ext0 > 0.0) || !(ext1 > 0.0)) {
            throw new RuntimeException("output_exporter: station '" + st.stem + "': grid extent " + num(ext0) + " x "
                + num(ext1) + " cannot frame an image.");
        }
        double extV = v == a0 ? ext0 : ext1;
        double extH = v == a0 ? ext1 : ext0;
        Camera fit = new Camera();
        fit.focal = new double[3];
        fit.focal[a0] = st.origin[0] + ext0 / 2.0;
        fit.focal[a1] = st.origin[1] + ext1 / 2.0;
        fit.focal[n] = st.value;
        double side = Math.signum(dir[n]);
        fit.position = fit.focal.clone();
        fit.position[n] += side * dist;
        fit.viewUp = new double[3];
        fit.viewUp[v] = Math.signum(c.viewUp[v]);
        fit.scale = extV / 2.0;
        // right = forward x up, forward = -side along n.
        double[] fwd = new double[3];
        fwd[n] = -side;
        double[] right = {
            fwd[1] * fit.viewUp[2] - fwd[2] * fit.viewUp[1],
            fwd[2] * fit.viewUp[0] - fwd[0] * fit.viewUp[2],
            fwd[0] * fit.viewUp[1] - fwd[1] * fit.viewUp[0] };
        PlaneFit pf = new PlaneFit();
        pf.camera = fit;
        pf.aspect = extH / extV;
        pf.seen = "seen from " + (side > 0 ? "+" : "-") + AXIS[n] + ", " + (right[h] > 0 ? "+" : "-") + AXIS[h]
            + " right, " + (fit.viewUp[v] > 0 ? "+" : "-") + AXIS[v] + " up";
        return pf;
    }

    // Range the displayer shows, as read; anything but two doubles throws.
    private static double[] displayedRange(ScalarDisplayer sd, String dispName) {
        Object r = vector(sd.getScalarDisplayQuantity().getRange(), 2);
        if (!(r instanceof double[])) {
            throw new RuntimeException("output_exporter: displayer '" + dispName + "': range read as " + r
                + ", not two numbers; the colorbar band cannot be labelled.");
        }
        return (double[]) r;
    }

    // Solid #f2f2f2 background, no axis triad, no legend, every annotation of the scene hidden (title,
    // logo, any other): the print is the field band only. Written before every print, never saved.
    // Signatures accepted by javac 2606 (2026-12-04): Scene.setBackgroundColorMode(BackgroundColorMode),
    // Scene.getSolidBackgroundColor().setColor(DoubleVector), Legend.setVisible(boolean),
    // AnnotationPropManager.getObjects(). SOLID shows exactly this colour in the print
    // (#f2f2f2 read back at the corners, 05.12.2026); printPlate's edge test reads it (tolerance 3) as background.
    private void prepareFieldScene(Scene sc, String sceneName, ScalarDisplayer sd) {
        sc.setBackgroundColorMode(BackgroundColorMode.SOLID);
        SolidBackgroundColor bg = sc.getSolidBackgroundColor();
        bg.setColor(new DoubleVector(SCENE_BACKGROUND));
        sc.setAxesVisible(false);
        sd.getLegend().setVisible(false); // Legend.setVisible(boolean), "Display color bar in scene" (get_doc 2606)
        int hidden = 0;
        for (Object o : sc.getAnnotationPropManager().getObjects()) {
            if (o instanceof AnnotationProp) {
                ((AnnotationProp) o).setVisible(false);
                hidden++;
            }
        }
        log("scene " + sceneName + ": background " + CapsulePlate.BACKGROUND_HEX + ", axes off, legend off, "
            + hidden + " annotation(s) hidden");
    }

    // Lays out the plate, prints the field band at its exact size to <out>.field.png, composes the three
    // bands into <out> and deletes the field print. checkFit: a plane, whose field must reach the frame.
    private CapsulePlate printPlate(Scene sc, String sceneName, String where, double aspect, List<String> groups,
                                    String key, double lo, double hi, File out, boolean checkFit) {
        CapsulePlate plate = CapsulePlate.layout(aspect, groups, key, lo, hi);
        File field = new File(out.getParentFile(), out.getName() + ".field.png");
        try {
            // Scene.printAndWait(String, int, int, int), verified by javac 2606.
            sc.printAndWait(field.getAbsolutePath(), VIEW_MAGNIFICATION, plate.fieldWidth, plate.fieldHeight);
        } catch (RuntimeException e) {
            throw new RuntimeException("output_exporter: " + where + ": print of '" + sceneName + "' failed: " + e.getMessage());
        }
        if (!field.isFile() || field.length() == 0L) {
            throw new RuntimeException("output_exporter: " + where + ": " + rel(field) + " was not written by '" + sceneName + "'.");
        }
        try {
            BufferedImage img = ImageIO.read(field);
            if (img == null) {
                throw new RuntimeException("output_exporter: " + where + ": " + rel(field) + " is no image ImageIO reads.");
            }
            if (checkFit && !CapsulePlate.fillsFrame(img)) {
                throw new RuntimeException("output_exporter: " + where + ": the field does not reach any edge of "
                    + rel(field) + "; the parallel scale convention of fitPlane is wrong.");
            }
            float[][] table = CapsulePlate.readColormap(colormapFile(), colormap);
            CapsulePlate.render(plate, img, key, lo, hi, table, out);
        } catch (java.io.IOException e) {
            throw new RuntimeException("output_exporter: " + where + ": composing " + rel(out) + " failed: " + e.getMessage());
        }
        if (!field.delete()) {
            throw new RuntimeException("output_exporter: " + where + ": cannot delete " + rel(field) + ".");
        }
        return plate;
    }

    // colormaps/<name>.colormap, looked up as ensureColormap does: next to the macro, else in the session
    // directory. "grayscale" needs no file (null); any other table without one throws.
    private File colormapFile() {
        String rel = COLORMAP_DIR + "/" + colormap + ".colormap";
        String path = resolvePath(rel);
        if (path != null && new File(path).isFile()) {
            return new File(path);
        }
        File f = new File(sessionBase, COLORMAP_DIR + File.separator + colormap + ".colormap");
        if (f.isFile()) {
            return f;
        }
        if (CapsulePlate.GRAYSCALE.equals(colormap)) {
            return null;
        }
        throw new RuntimeException("output_exporter: colormap '" + colormap + "': '" + rel + "' is neither next to the "
            + "macro nor in the session directory; the colorbar band is drawn from that file.");
    }

    private static String plateJson(CapsulePlate p) {
        return "{\"width\": " + p.width + ", \"height\": " + p.height + ", \"field\": [" + p.fieldWidth + ", "
            + p.fieldHeight + "], \"field_at\": [" + p.fieldX + ", " + p.fieldY + "], \"colorbar_side\": "
            + str(p.barRight ? "right" : "bottom") + ", \"title_lines\": " + p.titleLines.size() + "}";
    }

    // render.json "layout": the constants of template B, the same for every image.
    private String layoutJson() {
        return "{\"template\": \"B\", \"long_edge\": " + CapsulePlate.LONG_EDGE + ", \"margin\": " + CapsulePlate.MARGIN
            + ", \"gap\": " + CapsulePlate.GAP + ", \"font\": " + str(CapsulePlate.FONT) + ", \"title_px\": "
            + CapsulePlate.TITLE_PX + ", \"title_max_lines\": " + CapsulePlate.MAX_TITLE_LINES + ", \"label_px\": "
            + CapsulePlate.LABEL_PX + ", \"min_text_px\": " + CapsulePlate.MIN_TEXT_PX + ", \"background\": "
            + str(CapsulePlate.BACKGROUND_HEX) + ", \"colorbar\": {\"thickness\": " + CapsulePlate.BAR_THICKNESS
            + ", \"ticks\": " + CapsulePlate.TICKS + ", \"label_format\": " + str(CapsulePlate.TICK_FORMAT)
            + ", \"table\": " + str(colormap) + "}}";
    }

    // ================================================================= capsule plate (template B)
    // SPEC 3.3 image template in plain Java (java.awt, headless; no star.* type), so that other macros
    // (t9g, RenderXyzTable.java) can reuse it. Three bands separated by GAP px, MARGIN px at all four edges:
    //   title    top, one line per group, TITLE_PX, broken at ", " then at spaces, never shrunk, at most
    //            MAX_TITLE_LINES lines;
    //   field    full width less MARGIN px on each side;
    //   colorbar below, labelled with the CSV key of the layer, tick labels at LABEL_PX.
    // A field taller than wide gets the colorbar on its right. The long edge is LONG_EDGE px; the slack
    // left by rounding goes into the field band, the field centred in it. No text under MIN_TEXT_PX.
    public static final class CapsulePlate {
        public static final int LONG_EDGE = 1024;
        public static final int MARGIN = 20;
        public static final int GAP = 20;
        public static final int TITLE_PX = 22;
        public static final int LABEL_PX = 20;
        public static final int MIN_TEXT_PX = 18;
        public static final int MAX_TITLE_LINES = 4;
        public static final int BAR_THICKNESS = 24;
        public static final int TICK_LENGTH = 6;
        public static final int TEXT_PAD = 4;
        public static final int TICKS = 5;
        public static final String FONT = "SansSerif";
        public static final String TICK_FORMAT = "%.2f";
        public static final String BACKGROUND_HEX = "#f2f2f2";
        public static final Color BACKGROUND = new Color(0xf2, 0xf2, 0xf2);
        public static final Color INK = new Color(0x1a, 0x1a, 0x1a);
        public static final String GRAYSCALE = "grayscale";

        public int width;
        public int height;
        public int fieldX;
        public int fieldY;
        public int fieldWidth;
        public int fieldHeight;
        public int titleHeight;
        public boolean barRight;
        public List<String> titleLines;

        private CapsulePlate() {
        }

        public String titleText() {
            StringBuilder b = new StringBuilder();
            for (String l : titleLines) {
                b.append(b.length() > 0 ? "\n" : "").append(l);
            }
            return b.toString();
        }

        private static void headless() {
            if (System.getProperty("java.awt.headless") == null) {
                System.setProperty("java.awt.headless", "true");
            }
        }

        private static Font font(int px) {
            if (px < MIN_TEXT_PX) {
                throw new IllegalStateException("CapsulePlate: text of " + px + " px is under " + MIN_TEXT_PX + " px.");
            }
            return new Font(FONT, Font.PLAIN, px);
        }

        private static FontMetrics metrics(int px) {
            headless();
            BufferedImage scratch = new BufferedImage(1, 1, BufferedImage.TYPE_INT_RGB);
            Graphics2D g = scratch.createGraphics();
            g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
            g.setFont(font(px));
            FontMetrics fm = g.getFontMetrics();
            g.dispose();
            return fm;
        }

        public static String tick(double v) {
            return String.format(Locale.ROOT, TICK_FORMAT, v);
        }

        // aspect: field width / field height. groups: the title groups in order. key, lo, hi: the CSV key
        // and range of the layer, measured for the colorbar band.
        public static CapsulePlate layout(double aspect, List<String> groups, String key, double lo, double hi) {
            if (!(aspect > 0.0) || Double.isInfinite(aspect)) {
                throw new IllegalArgumentException("CapsulePlate: field aspect " + aspect + " is not a positive number.");
            }
            FontMetrics tm = metrics(TITLE_PX);
            FontMetrics lm = metrics(LABEL_PX);
            int labelH = lm.getHeight();
            int tickW = 0;
            for (int k = 0; k < TICKS; k++) {
                tickW = Math.max(tickW, lm.stringWidth(tick(lo + (hi - lo) * k / (TICKS - 1))));
            }
            int keyW = lm.stringWidth(key);
            boolean right = aspect < 1.0;
            int textW = LONG_EDGE - 2 * MARGIN;
            for (int pass = 0; pass < 8; pass++) {
                List<String> lines = wrap(groups, tm, textW);
                CapsulePlate p = new CapsulePlate();
                p.barRight = right;
                p.titleLines = lines;
                p.titleHeight = lines.size() * tm.getHeight();
                int fw;
                int fh;
                if (!right) {
                    int band = BAR_THICKNESS + TICK_LENGTH + labelH + TEXT_PAD + labelH;
                    int fhMax = LONG_EDGE - 2 * MARGIN - p.titleHeight - 2 * GAP - band;
                    if (keyW > LONG_EDGE - 2 * MARGIN) {
                        throw new IllegalArgumentException("CapsulePlate: colorbar key '" + key + "' is wider than the plate.");
                    }
                    fw = Math.min(LONG_EDGE - 2 * MARGIN, (int) Math.floor(aspect * fhMax));
                    fh = Math.min(fhMax, (int) Math.round(fw / aspect));
                    p.width = fw + 2 * MARGIN;
                    p.height = MARGIN + p.titleHeight + GAP + fh + GAP + band + MARGIN;
                } else {
                    int band = Math.max(keyW, BAR_THICKNESS + TICK_LENGTH + TEXT_PAD + tickW);
                    int fwMax = LONG_EDGE - 3 * MARGIN - band;
                    int fhMax = LONG_EDGE - 2 * MARGIN - p.titleHeight - GAP;
                    fh = Math.min(fhMax, (int) Math.floor(fwMax / aspect));
                    fw = Math.min(fwMax, (int) Math.round(fh * aspect));
                    p.width = MARGIN + fw + MARGIN + band + MARGIN;
                    p.height = MARGIN + p.titleHeight + GAP + fh + MARGIN;
                }
                if (fw < 1 || fh < 1) {
                    throw new IllegalArgumentException("CapsulePlate: no room left for the field (" + fw + " x " + fh + ").");
                }
                p.fieldWidth = fw;
                p.fieldHeight = fh;
                int slack = LONG_EDGE - Math.max(p.width, p.height);
                int padX = 0;
                int padY = 0;
                if (p.width >= p.height) {
                    padX = slack;
                    p.width += slack;
                } else {
                    padY = slack;
                    p.height += slack;
                }
                // A plate narrower than its title (a tall field) is widened to the title, up to LONG_EDGE,
                // with field and colorbar centred: the title is never shrunk.
                int need = Math.min(LONG_EDGE, widest(lines, tm) + 2 * MARGIN);
                if (p.width < need) {
                    padX += need - p.width;
                    p.width = need;
                }
                p.fieldX = MARGIN + padX / 2;
                p.fieldY = MARGIN + p.titleHeight + GAP + padY / 2;
                int room = p.width - 2 * MARGIN;
                if (widest(lines, tm) <= room) {
                    return p;
                }
                textW = room;
            }
            throw new IllegalArgumentException("CapsulePlate: the title does not settle on a width.");
        }

        private static int widest(List<String> lines, FontMetrics fm) {
            int w = 0;
            for (String l : lines) {
                w = Math.max(w, fm.stringWidth(l));
            }
            return w;
        }

        // One line per group at least; a group too wide is broken after ", " (the comma stays), then at
        // spaces. A word wider than the line, or more than MAX_TITLE_LINES lines, throws: never shrunk.
        public static List<String> wrap(List<String> groups, FontMetrics fm, int maxW) {
            List<String> out = new ArrayList<String>();
            for (String g : groups) {
                String[] parts = g.split(", ", -1);
                String line = "";
                for (int i = 0; i < parts.length; i++) {
                    String chunk = parts[i] + (i < parts.length - 1 ? "," : "");
                    String cand = line.isEmpty() ? chunk : line + " " + chunk;
                    if (fm.stringWidth(cand) <= maxW) {
                        line = cand;
                        continue;
                    }
                    if (!line.isEmpty()) {
                        out.add(line);
                        line = "";
                    }
                    for (String word : chunk.split(" ")) {
                        if (fm.stringWidth(word) > maxW) {
                            throw new IllegalArgumentException("CapsulePlate: title word '" + word + "' is wider than "
                                + maxW + " px at " + TITLE_PX + " px.");
                        }
                        cand = line.isEmpty() ? word : line + " " + word;
                        if (fm.stringWidth(cand) <= maxW) {
                            line = cand;
                        } else {
                            out.add(line);
                            line = word;
                        }
                    }
                }
                if (!line.isEmpty()) {
                    out.add(line);
                }
            }
            if (out.size() > MAX_TITLE_LINES) {
                throw new IllegalArgumentException("CapsulePlate: title takes " + out.size() + " lines at " + TITLE_PX
                    + " px, more than " + MAX_TITLE_LINES + ": " + out);
            }
            return out;
        }

        // ColorValues of a ParaView-style .colormap ([pos, r, g, b, ...], all 0..1) as rows {pos, r, g, b}.
        // file null: the grayscale ramp, only for "grayscale".
        public static float[][] readColormap(java.io.File file, String name) throws java.io.IOException {
            if (file == null) {
                if (!GRAYSCALE.equals(name)) {
                    throw new IllegalArgumentException("CapsulePlate: colormap '" + name + "' has no file.");
                }
                return new float[][] { { 0f, 0f, 0f, 0f }, { 1f, 1f, 1f, 1f } };
            }
            String text = new String(java.nio.file.Files.readAllBytes(file.toPath()), java.nio.charset.StandardCharsets.UTF_8);
            int k = text.indexOf("'ColorValues'");
            int a = k < 0 ? -1 : text.indexOf('[', k);
            int b = a < 0 ? -1 : text.indexOf(']', a);
            if (b < 0) {
                throw new IllegalArgumentException("CapsulePlate: " + file.getName() + " has no ColorValues list.");
            }
            String[] nums = text.substring(a + 1, b).split(",");
            if (nums.length < 8 || nums.length % 4 != 0) {
                throw new IllegalArgumentException("CapsulePlate: " + file.getName() + " ColorValues holds " + nums.length
                    + " numbers, not groups of 4 (at least 2).");
            }
            float[][] t = new float[nums.length / 4][4];
            for (int i = 0; i < nums.length; i++) {
                float v = Float.parseFloat(nums[i].trim());
                if (v < 0f || v > 1f) {
                    throw new IllegalArgumentException("CapsulePlate: " + file.getName() + " ColorValues has " + v
                        + " outside 0..1.");
                }
                t[i / 4][i % 4] = v;
            }
            return t;
        }

        // Linear in RGB between the two rows around t (0..1, clamped).
        public static Color colorAt(float[][] t, double x) {
            double s = Math.max(0.0, Math.min(1.0, x));
            int i = 0;
            while (i < t.length - 2 && s > t[i + 1][0]) {
                i++;
            }
            double span = t[i + 1][0] - t[i][0];
            double w = span > 0.0 ? Math.max(0.0, Math.min(1.0, (s - t[i][0]) / span)) : 0.0;
            float[] c = new float[3];
            for (int j = 0; j < 3; j++) {
                c[j] = (float) (t[i][j + 1] + w * (t[i + 1][j + 1] - t[i][j + 1]));
            }
            return new Color(c[0], c[1], c[2]);
        }

        // True when the field covers more than half of at least one edge of its print: a field framed by
        // background on all four sides was not fitted.
        public static boolean fillsFrame(BufferedImage f) {
            int w = f.getWidth();
            int h = f.getHeight();
            int[] counts = new int[4];
            for (int x = 0; x < w; x++) {
                counts[0] += isBackground(f.getRGB(x, 0)) ? 0 : 1;
                counts[1] += isBackground(f.getRGB(x, h - 1)) ? 0 : 1;
            }
            for (int y = 0; y < h; y++) {
                counts[2] += isBackground(f.getRGB(0, y)) ? 0 : 1;
                counts[3] += isBackground(f.getRGB(w - 1, y)) ? 0 : 1;
            }
            return 2 * counts[0] > w || 2 * counts[1] > w || 2 * counts[2] > h || 2 * counts[3] > h;
        }

        private static boolean isBackground(int rgb) {
            int r = (rgb >> 16) & 0xff;
            int g = (rgb >> 8) & 0xff;
            int b = rgb & 0xff;
            return Math.abs(r - 0xf2) <= 3 && Math.abs(g - 0xf2) <= 3 && Math.abs(b - 0xf2) <= 3;
        }

        // Composes title, field and colorbar into out (PNG). The field must be fieldWidth x fieldHeight.
        public static void render(CapsulePlate p, BufferedImage field, String key, double lo, double hi,
                                  float[][] table, java.io.File out) throws java.io.IOException {
            if (field.getWidth() != p.fieldWidth || field.getHeight() != p.fieldHeight) {
                throw new IllegalArgumentException("CapsulePlate: field is " + field.getWidth() + "x" + field.getHeight()
                    + ", the plate expects " + p.fieldWidth + "x" + p.fieldHeight + ".");
            }
            headless();
            BufferedImage img = new BufferedImage(p.width, p.height, BufferedImage.TYPE_INT_RGB);
            Graphics2D g = img.createGraphics();
            g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
            g.setColor(BACKGROUND);
            g.fillRect(0, 0, p.width, p.height);

            g.setColor(INK);
            g.setFont(font(TITLE_PX));
            FontMetrics tm = g.getFontMetrics();
            for (int i = 0; i < p.titleLines.size(); i++) {
                g.drawString(p.titleLines.get(i), MARGIN, MARGIN + i * tm.getHeight() + tm.getAscent());
            }

            g.drawImage(field, p.fieldX, p.fieldY, null);

            g.setFont(font(LABEL_PX));
            FontMetrics lm = g.getFontMetrics();
            if (!p.barRight) {
                int x0 = p.fieldX;
                int len = p.fieldWidth;
                int y0 = p.height - MARGIN - (BAR_THICKNESS + TICK_LENGTH + lm.getHeight() + TEXT_PAD + lm.getHeight());
                for (int i = 0; i < len; i++) {
                    g.setColor(colorAt(table, len == 1 ? 0.0 : (double) i / (len - 1)));
                    g.drawLine(x0 + i, y0, x0 + i, y0 + BAR_THICKNESS - 1);
                }
                g.setColor(INK);
                g.drawRect(x0, y0, len - 1, BAR_THICKNESS - 1);
                int ty = y0 + BAR_THICKNESS;
                for (int k = 0; k < TICKS; k++) {
                    int x = x0 + (int) Math.round((len - 1) * (double) k / (TICKS - 1));
                    g.drawLine(x, ty, x, ty + TICK_LENGTH - 1);
                    String s = tick(lo + (hi - lo) * k / (TICKS - 1));
                    int sw = lm.stringWidth(s);
                    int sx = Math.max(MARGIN, Math.min(p.width - MARGIN - sw, x - sw / 2));
                    g.drawString(s, sx, ty + TICK_LENGTH + lm.getAscent());
                }
                int kw = lm.stringWidth(key);
                g.drawString(key, x0 + (len - kw) / 2, ty + TICK_LENGTH + lm.getHeight() + TEXT_PAD + lm.getAscent());
            } else {
                int x0 = p.fieldX + p.fieldWidth + MARGIN;
                g.setColor(INK);
                g.drawString(key, x0, p.fieldY + lm.getAscent());
                int y0 = p.fieldY + lm.getHeight() + TEXT_PAD + lm.getHeight() / 2;
                int len = p.fieldY + p.fieldHeight - lm.getHeight() / 2 - y0;
                if (len < 2) {
                    throw new IllegalArgumentException("CapsulePlate: no room for a vertical colorbar.");
                }
                for (int i = 0; i < len; i++) {
                    g.setColor(colorAt(table, 1.0 - (double) i / (len - 1)));
                    g.drawLine(x0, y0 + i, x0 + BAR_THICKNESS - 1, y0 + i);
                }
                g.setColor(INK);
                g.drawRect(x0, y0, BAR_THICKNESS - 1, len - 1);
                int tx = x0 + BAR_THICKNESS;
                for (int k = 0; k < TICKS; k++) {
                    int y = y0 + (int) Math.round((len - 1) * (1.0 - (double) k / (TICKS - 1)));
                    g.drawLine(tx, y, tx + TICK_LENGTH - 1, y);
                    String s = tick(lo + (hi - lo) * k / (TICKS - 1));
                    g.drawString(s, tx + TICK_LENGTH + TEXT_PAD, y + (lm.getAscent() - lm.getDescent()) / 2);
                }
            }
            g.dispose();
            if (!ImageIO.write(img, "png", out)) {
                throw new java.io.IOException("no PNG writer for " + out.getName());
            }
        }
    }

    // The cameras (card.stations and card.views) are declared in metres for D = 1 m.
    // With a length parameter, the cameras are declared in units of it and scaled here to metres, so a case
    // whose length is not 1 m (a card proposed from a probe of an unprepared .sim) needs no rescaled mesh.
    private void requireUnitD() {
        cameraScaleResolved = true;
        if (unitParameter == null) {
            log("card body.length.parameter is null: cameras taken in metres, no unit parameter checked");
            return;
        }
        Object o = sim.getGlobalParameterManager().hasObject(unitParameter);
        if (!(o instanceof ScalarGlobalParameter)) {
            throw new RuntimeException("output_exporter: missing global parameter '" + unitParameter + "'.");
        }
        double d = ((ScalarGlobalParameter) o).getQuantity().getSIValue();
        if (!(d > 0.0) || Double.isInfinite(d)) {
            throw new RuntimeException("output_exporter: " + unitParameter + " reads " + d + " m, not a length.");
        }
        cameraScale = d;
        if (Math.abs(d - 1.0) > 1.0e-12) {
            log("cameras declared in units of " + unitParameter + " = " + d + " m, scaled to metres");
        }
    }

    private static double[] scaled(double[] v, double f) {
        double[] r = new double[v.length];
        for (int i = 0; i < v.length; i++) {
            r[i] = v[i] * f;
        }
        return r;
    }

    // Leaves section_<plane> as the only part the plane displayer shows, with the two calls recorded in
    // the 2606 GUI on 29.09: the query is cleared, then the part list is set to that one section.
    private void showOnlySection(ScalarDisplayer sd, String plane) {
        if (twoD) {
            log("plane " + plane + ": section_" + plane + " painted as region '" + fluidRegion + "' (" + SUBSTITUTION_REASON + ")");
            sd.getInputParts().setQuery(null);
            sd.getInputParts().setObjects(region(fluidRegion));
            return;
        }
        Object target = derivedPart("section_" + plane);
        if (!(target instanceof NamedObject)) {
            throw new RuntimeException("output_exporter: derived part 'section_" + plane + "' is not a NamedObject.");
        }
        // TODO(unverified signature): the recording passes a variable of the part's own class; NamedObject
        // is the type addPart takes in run_macro.java. If javac rejects it, cast to that class instead.
        sd.getInputParts().setQuery(null);
        sd.getInputParts().setObjects((NamedObject) target);
    }

    // Leaves the parts of card.views.parts (boundaries of card.body.fluid_region, Derived Parts or
    // regions, see viewPart) as the only parts the view displayer shows: the query is cleared, then the
    // part list is set to that array, as run_macro.provisionPrismOffControl does with its part surfaces.
    // TODO(unverified signature): setObjects with a NamedObject[] (the parts may be of mixed classes);
    // run_macro.java passes a PartSurface[].
    private void showOnlyParts(ScalarDisplayer sd, View v) {
        Region fluid = region(fluidRegion);
        NamedObject[] parts = new NamedObject[v.partNames.length];
        for (int k = 0; k < parts.length; k++) {
            String painted = paintedPart(v.partNames[k]);
            if (!painted.equals(v.partNames[k])) {
                log("view " + v.file + ": " + v.partNames[k] + " painted as region '" + painted + "' (" + SUBSTITUTION_REASON + ")");
            }
            parts[k] = viewPart(fluid, painted);
        }
        sd.getInputParts().setQuery(null);
        sd.getInputParts().setObjects(parts);
    }

    // Each setter is written only if the value read differs, as in run_macro.fixCamera; same calls.
    private void setCamera(Scene sc, String sceneName, Camera c) {
        if (!cameraScaleResolved) {
            requireUnitD();
        }
        double[] focal = scaled(c.focal, cameraScale);
        double[] position = scaled(c.position, cameraScale);
        double[] viewUp = c.viewUp;
        double scale = c.scale * cameraScale;
        // TODO(unverified signature): CurrentView.getProjectionMode() (deprecated on 2606, kept) and
        // setProjectionMode(VisProjectionMode.PARALLEL), same calls as run_macro.java.
        Object mode = sc.getCurrentView().getProjectionMode();
        if (!isParallel(mode)) {
            sc.getCurrentView().setProjectionMode(VisProjectionMode.PARALLEL);
        }
        if (!near(vec3(sc.getCurrentView().getFocalPoint()), focal)) {
            sc.getCurrentView().setFocalPoint(new DoubleVector(focal));
        }
        if (!near(vec3(sc.getCurrentView().getPosition()), position)) {
            sc.getCurrentView().setPosition(new DoubleVector(position));
        }
        if (!near(vec3(sc.getCurrentView().getViewUp()), viewUp)) {
            sc.getCurrentView().setViewUp(new DoubleVector(viewUp));
        }
        // TODO(unverified signature): ParallelScale.getValue()/setValue(double), deprecated on 2606 and
        // kept: no replacement is in any source this chain may use.
        ParallelScale ps = (ParallelScale) sc.getCurrentView().getParallelScale();
        if (ps == null) {
            throw new RuntimeException("output_exporter: '" + sceneName + "' has no parallel scale.");
        }
        if (!near(new double[] { ps.getValue() }, new double[] { scale })) {
            ps.setValue(scale);
        }
    }

    // Measured on 2606 (run_macro.java): after setProjectionMode(PARALLEL) the getter returns Integer 1.
    private static boolean isParallel(Object mode) {
        return Integer.valueOf(1).equals(mode) || VisProjectionMode.PARALLEL.equals(mode)
            || (mode != null && "PARALLEL".equalsIgnoreCase(mode.toString()));
    }

    // A camera vector for the "differs" test; anything but three doubles is null and forces the write.
    private static double[] vec3(Object o) {
        Object v = vector(o, 3);
        return v instanceof double[] ? (double[]) v : null;
    }

    private static boolean near(double[] a, double[] b) {
        if (a == null || a.length != b.length) {
            return false;
        }
        for (int i = 0; i < a.length; i++) {
            if (Math.abs(a[i] - b[i]) > 1.0e-9 * Math.max(1.0, Math.abs(b[i]))) {
                return false;
            }
        }
        return true;
    }

    // ---- camera and colorbar as read, same getters and same JSON shape as manifest_writer.java: a value
    // of an unexpected type is written as null with a "<key>_read_as" sibling and logged.
    private String cameraJson(Scene sc, String where) {
        Object focal = vector(sc.getCurrentView().getFocalPoint(), 3);
        Object position = vector(sc.getCurrentView().getPosition(), 3);
        Object up = vector(sc.getCurrentView().getViewUp(), 3);
        ParallelScale ps = (ParallelScale) sc.getCurrentView().getParallelScale();
        Object scale = ps == null ? new Unexpected(null) : (Object) Double.valueOf(ps.getValue());
        Object projection = projectionRead(sc.getCurrentView().getProjectionMode(), where);
        return "{" + slot("focal_point", focal, where) + ", " + slot("position", position, where)
            + ", " + slot("view_up", up, where) + ", " + slot("parallel_scale", scale, where)
            + ", " + slot("projection", projection, where) + "}";
    }

    // An integer is written as read (1 is parallel, measured on 2606); anything else as lower-case text.
    private Object projectionRead(Object o, String where) {
        if (o instanceof Number) {
            return Long.valueOf(((Number) o).longValue());
        }
        if (o == null) {
            return new Unexpected(null);
        }
        return String.valueOf(o).toLowerCase(Locale.ROOT);
    }

    // TODO(unverified signature): ScalarDisplayQuantity.getRange() (deprecated on 2606, kept); same call
    // as manifest_writer.java.
    private String colorbarJson(ScalarDisplayer sd, String dispName) {
        Object range = vector(sd.getScalarDisplayQuantity().getRange(), 2);
        Legend legend = sd.getLegend();
        Object levels = integerOrUnexpected(legend.getLevels()); // getter of a verified setter
        Object labels = integerOrUnexpected(legend.getNumberOfLabels()); // getter of a recorded setter
        Object format = legend.getLabelFormat(); // getter of a recorded setter
        if (format != null && !(format instanceof String)) {
            format = new Unexpected(format);
        }
        Object clip = sd.getScalarDisplayQuantity().getClip(); // getter of a verified setter
        Object fill = sd.getFillMode(); // getter of a verified setter
        String clipText = ClipMode.NONE.equals(clip) ? "CLIP_NONE" : String.valueOf(clip);
        String fillText = ScalarFillMode.NODE_FILLED.equals(fill) ? "smooth_filled" : String.valueOf(fill);
        return "{" + slot("range", range, dispName) + ", " + slot("levels", levels, dispName)
            + ", \"clip\": " + str(clipText) + ", " + slot("labels", labels, dispName)
            + ", " + slot("label_format", format, dispName) + ", \"contour_style\": " + str(fillText)
            + ", " + slot("colormap", colormapRead(legend), dispName) + "}";
    }

    // The legend's lookup table, written as its presentation name. Anything but a named object is
    // written as null with a "colormap_read_as" sibling.
    private static Object colormapRead(Legend legend) {
        Object t = legend.getLookupTable(); // getter of a recorded setter
        if (t instanceof NamedObject) {
            return ((NamedObject) t).getPresentationName();
        }
        return new Unexpected(t);
    }

    private static Object integerOrUnexpected(Object o) {
        if (o instanceof Integer || o instanceof Long || o instanceof Short || o instanceof Byte) {
            return Long.valueOf(((Number) o).longValue());
        }
        return new Unexpected(o);
    }

    // What a getter read when its type was not the one expected: "<simple class name>: <toString()>".
    private static final class Unexpected {
        final String text;

        Unexpected(Object o) {
            String s;
            try {
                s = o instanceof double[] ? Arrays.toString((double[]) o) : String.valueOf(o);
            } catch (RuntimeException e) {
                s = "toString() threw " + e.getClass().getSimpleName();
            }
            text = o == null ? "null" : o.getClass().getSimpleName() + ": " + s;
        }
    }

    // A DoubleVector or a double[] of n components; anything else, or another length, is Unexpected.
    // TODO(unverified signature): DoubleVector.toDoubleArray(); used by run_macro.java.
    private static Object vector(Object o, int n) {
        double[] a = null;
        if (o instanceof DoubleVector) {
            a = ((DoubleVector) o).toDoubleArray();
        } else if (o instanceof double[]) {
            a = (double[]) o;
        }
        if (a == null || a.length != n) {
            return new Unexpected(o);
        }
        return a;
    }

    private String slot(String key, Object v, String where) {
        if (v instanceof Unexpected) {
            String text = scrub(((Unexpected) v).text);
            log(where + " " + key + "_read_as: " + text);
            return str(key) + ": null, " + str(key + "_read_as") + ": " + str(text);
        }
        String json;
        if (v instanceof double[]) {
            double[] a = (double[]) v;
            StringBuilder sb = new StringBuilder("[");
            for (int i = 0; i < a.length; i++) {
                sb.append(i == 0 ? "" : ", ").append(num(a[i]));
            }
            json = sb.append(']').toString();
        } else if (v instanceof Double) {
            json = num(((Double) v).doubleValue());
        } else if (v instanceof Long) {
            json = v.toString();
        } else if (v == null || v instanceof String) {
            json = str((String) v);
        } else {
            throw new IllegalStateException("output_exporter: slot '" + key + "' holds " + v.getClass().getName() + ".");
        }
        return str(key) + ": " + json;
    }

    // Same escaping as run_macro.str.
    private static String str(String s) {
        if (s == null) {
            return "null";
        }
        StringBuilder sb = new StringBuilder();
        sb.append('"');
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c == '"' || c == '\\') {
                sb.append('\\').append(c);
            } else if (c == '\n') {
                sb.append("\\n");
            } else if (c == '\r') {
                sb.append("\\r");
            } else if (c == '\t') {
                sb.append("\\t");
            } else if (c < 0x20) {
                sb.append(String.format(Locale.ROOT, "\\u%04x", Integer.valueOf(c)));
            } else {
                sb.append(c);
            }
        }
        sb.append('"');
        return sb.toString();
    }

    // ================================================================= step 4: setup.txt
    private File writeSetupTxt() {
        File html = new File(pointDir, "summary_" + alias + ".html");
        exportSummaryReportHtml(html);
        if (!html.isFile() || html.length() == 0L) {
            throw new RuntimeException("output_exporter: summary report '" + rel(html) + "' was not written.");
        }
        if (html.lastModified() < startMillis - FRESHNESS_SLACK_MS) {
            throw new RuntimeException("output_exporter: summary report '" + rel(html)
                + "' predates this session; refusing a stale report.");
        }
        List<String> htmlLines = readLines(html);
        String trimmed = redact(processReport(htmlLines));
        File setup = new File(pointDir, "setup.txt");
        writeTextFile(setup, trimmed);
        log(rel(setup) + " html_bytes=" + html.length() + " setup_bytes="
            + trimmed.getBytes(StandardCharsets.UTF_8).length);
        return setup;
    }

    // Summary Report to HTML; the call is executed code from the owner's own macro. The freshness
    // check in writeSetupTxt runs right after it.
    private void exportSummaryReportHtml(File html) {
        new SimulationSummaryReporter().report(sim, html.getAbsolutePath());
    }

    // ---- TrimReportForAI port: processReport, parseSimpleTable, parseTreeTable and helpers. Logic
    // unchanged; rewritten to this file's style only (explicit generics, braces, indexed loops).
    private String processReport(List<String> lines) {
        StringBuilder sb = new StringBuilder();

        int simPropsLine = -1;
        int solutionLine = -1;
        for (int i = 0; i < lines.size(); i++) {
            String ln = lines.get(i);
            if (ln.contains("<H3>Simulation Properties</H3>")) {
                simPropsLine = i;
            }
            if (ln.contains("<H3>Solution</H3>")) {
                solutionLine = i;
            }
        }

        sb.append("============================================================\n");
        sb.append("STAR-CCM+ SIMULATION REPORT (AI-TRIMMED)\n");
        sb.append("============================================================\n");
        if (simPropsLine > 0) {
            sb.append(parseSimpleTable(lines, 0, simPropsLine));
        }

        Pattern secPat = Pattern.compile(
            "<tr[^>]*><td class=\"node\"><tt>(?:&nbsp;){2}\\+-(\\d+)&nbsp;</tt>(.*?)</td>"
        );
        List<int[]> ranges = new ArrayList<int[]>();
        List<String> names = new ArrayList<String>();
        for (int i = 0; i < lines.size(); i++) {
            Matcher m = secPat.matcher(lines.get(i));
            if (m.find()) {
                names.add(stripHtml(m.group(2)));
                ranges.add(new int[] { i, -1 });
            }
        }
        for (int i = 0; i < ranges.size(); i++) {
            ranges.get(i)[1] = (i + 1 < ranges.size())
                ? ranges.get(i + 1)[0]
                : ((solutionLine > 0) ? solutionLine : lines.size());
        }

        List<String> omitted = new ArrayList<String>();
        for (int i = 0; i < names.size(); i++) {
            if (!KEEP_SECTIONS.contains(names.get(i))) {
                omitted.add(names.get(i));
            }
        }
        sb.append(trimBlock(omitted));
        log("setup.txt omitted sections=" + omitted.size() + " " + omitted);

        sb.append("\n============================================================\n");
        sb.append("SIMULATION PROPERTIES\n");
        sb.append("============================================================\n");
        for (int i = 0; i < names.size(); i++) {
            if (!KEEP_SECTIONS.contains(names.get(i))) {
                continue;
            }
            sb.append("\n--- ").append(names.get(i)).append(" ---\n");
            sb.append(parseTreeTable(lines, ranges.get(i)[0], ranges.get(i)[1]));
        }

        if (solutionLine > 0) {
            sb.append("\n============================================================\n");
            sb.append("SOLUTION\n");
            sb.append("============================================================\n");
            sb.append(parseSimpleTable(lines, solutionLine, lines.size()));
        }
        return sb.toString();
    }

    // Not in TrimReportForAI as published. The top-level sections of the report that are not in
    // KEEP_SECTIONS, in report order, named in a [Trim] block after the hardware summary, so that a
    // reader knows what the trim left out before reading the properties: a section the list does not
    // know (a new physics model, a renamed node) would otherwise vanish without a trace. "[]" when
    // nothing is left out.
    private String trimBlock(List<String> omitted) {
        StringBuilder sb = new StringBuilder();
        sb.append("\n[Trim]\n");
        sb.append("  Omitted Sections: [");
        for (int i = 0; i < omitted.size(); i++) {
            if (i > 0) {
                sb.append(", ");
            }
            sb.append(omitted.get(i));
        }
        sb.append("]\n");
        return sb.toString();
    }

    private String parseSimpleTable(List<String> lines, int start, int end) {
        StringBuilder sb = new StringBuilder();
        Pattern boldPat = Pattern.compile("<b>([^<]+)</b>");
        Pattern tdPat = Pattern.compile("<td[^>]*>(.*?)</td>");

        // Key and value <td> may sit on separate lines: join each <tr> first.
        List<String> trBlocks = new ArrayList<String>();
        StringBuilder currentTr = null;
        for (int i = start; i < end && i < lines.size(); i++) {
            String ln = lines.get(i);
            if (ln.contains("<H2>") || ln.contains("<H3>")) {
                if (currentTr != null) {
                    trBlocks.add(currentTr.toString());
                    currentTr = null;
                }
                trBlocks.add(ln);
            } else if (ln.contains("<tr")) {
                if (currentTr != null) {
                    trBlocks.add(currentTr.toString());
                }
                currentTr = new StringBuilder(ln);
            } else if (currentTr != null) {
                currentTr.append(" ").append(ln);
            }
        }
        if (currentTr != null) {
            trBlocks.add(currentTr.toString());
        }

        for (int b = 0; b < trBlocks.size(); b++) {
            String block = trBlocks.get(b);
            if (block.contains("<H2>") || block.contains("<H3>")) {
                String t = stripHtml(block).trim();
                if (!t.isEmpty()) {
                    sb.append(t).append("\n");
                }
                continue;
            }
            Matcher bm = boldPat.matcher(block);
            if (bm.find() && !block.contains("class=\"node\"")) {
                sb.append("\n[").append(bm.group(1).trim()).append("]\n");
                continue;
            }
            List<String> tds = new ArrayList<String>();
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

    private String parseTreeTable(List<String> lines, int start, int end) {
        StringBuilder sb = new StringBuilder();
        Pattern ttPat = Pattern.compile("<tt>(.*?)</tt>");
        // Lazy up to the closing </td>, not [^<]+: reversible reactions arrive unescaped
        // ("<b>2O+M<=>O2+M</b>") and the old class cut the name at "<".
        Pattern namePat = Pattern.compile("</tt>(?:<b>)?(.+?)(?:</b>)?</td>");
        Pattern keyPat = Pattern.compile("(?:first-)?prop-key\">([^<]+)</td>");
        Pattern valPat = Pattern.compile("(?:first-)?prop-value\">(?:<IT>)?([^<]+)(?:</IT>)?</td>");

        for (int i = start; i < end && i < lines.size(); i++) {
            String ln = lines.get(i);
            if (!ln.contains("class=\"node\"")
                && !ln.contains("prop-key")
                && !ln.contains("first-prop-key")) {
                continue;
            }

            String pKey = null;
            String pVal = null;
            Matcher km = keyPat.matcher(ln);
            if (km.find()) {
                pKey = km.group(1).trim();
            }
            Matcher vm = valPat.matcher(ln);
            if (vm.find()) {
                pVal = vm.group(1).trim();
            }
            if (pKey != null && SKIP_PROPS.contains(pKey)) {
                continue;
            }
            if (pVal != null && pVal.replace("&nbsp;", "").trim().isEmpty()) {
                pVal = null;
            }

            String nodeName = null;
            int depth = 0;
            Matcher ttm = ttPat.matcher(ln);
            if (ttm.find()) {
                depth = computeDepth(ttm.group(1));
                Matcher nm = namePat.matcher(ln);
                if (nm.find()) {
                    nodeName = nm.group(1).trim();
                }
            }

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

    // Tree depth from the <tt> content: "|" is a parent level, "+-" or "`-" adds one.
    private static int computeDepth(String ttContent) {
        String s = ttContent.replace("&nbsp;", " ");
        int d = 0;
        for (int i = 0; i < s.length(); i++) {
            if (s.charAt(i) == '|') {
                d++;
            }
        }
        if (s.contains("+-") || s.contains("`-")) {
            d++;
        }
        return d;
    }

    private static String stripHtml(String s) {
        return s.replaceAll("<[^>]*>", "");
    }

    private static String spaces(int n) {
        char[] arr = new char[n];
        Arrays.fill(arr, ' ');
        return new String(arr);
    }

    // Not in TrimReportForAI. The report header carries the .sim location ("Simulation: <path>") and
    // host names. A value that looks like an absolute path is cut to its last component; a value under
    // a REDACT_KEYS key is replaced. Applies to every line, not only the header.
    // After that, every line is searched for the same things where they are not the whole value of a
    // key: an absolute path inside a longer value is cut to its last component, and an IPv4 address,
    // a licence server written port@host and an e-mail address are replaced.
    private static final Pattern PATH_TOKEN = Pattern.compile(
        "(?<![\\w\\\\/.:-])(?:[A-Za-z]:[\\\\/]|\\\\\\\\)[^\\s|,;\"'<>()\\[\\]]*"
        + "|(?<![^\\s\\[(\"'=,])/[\\w.~+-]+(?:/[\\w.~+@%-]*)+");
    private static final Pattern IPV4_TOKEN = Pattern.compile(
        "(?<![\\w.])(?:(?:25[0-5]|2[0-4]\\d|1?\\d?\\d)\\.){3}(?:25[0-5]|2[0-4]\\d|1?\\d?\\d)(?![\\w.])");
    private static final Pattern PORT_AT_HOST = Pattern.compile(
        "(?<![\\w.])\\d{2,5}@[A-Za-z0-9][\\w.-]*");
    private static final Pattern EMAIL_TOKEN = Pattern.compile(
        "[\\w.+-]+@[\\w-]+(?:\\.[\\w-]+)+");

    private String redact(String text) {
        String[] lines = text.split("\n", -1);
        StringBuilder sb = new StringBuilder();
        int redactions = 0;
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
                    redactions++;
                }
            }
            ln = redactTokens(ln, tokens);
            sb.append(ln);
            if (i < lines.length - 1) {
                sb.append('\n');
            }
        }
        log("setup.txt redactions=" + (redactions + tokens[0]) + " (values " + redactions
            + ", tokens inside a line " + tokens[0] + ")");
        return sb.toString();
    }

    // One line, with every path, address and licence server inside it replaced. count[0] is raised
    // by the number of replacements.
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

    // ================================================================= step 5: freshness
    // Three anchors, each read from setup.txt, summary.json and the live session. cells and iterations
    // are enforced: all three must be equal (contract v10; run mode now saves at the iteration
    // summary.json reports, with no extra iteration). cd is recorded only, never a gate: forces.cd is
    // a pooled window mean for stationary / no_steady_state. The live iteration is the one of
    // SimulationIterator.getCurrentIteration(), the call run_macro.java reads it with.
    // With the case macro's summary.json there is no run-mode anchor to compare: staleness.json records
    // the setup.txt and live iterations, the setup.txt cells and the planes, and enforces nothing.
    private void checkStaleness(File setup) {
        if (caseSummary != null) {
            checkStalenessCase(setup);
            return;
        }
        List<String> s = readLines(setup);
        String json = readText(new File(pointDir, SUMMARY_NAME));

        Long setupIterations = setupIterations(s);
        Long setupCells = setupCells(s);
        Double setupCd = setupCd(s);

        long jsonIterations = jsonLong(json, "convergence", "iterations");
        long jsonCells = jsonLong(json, "mesh", "cells");
        double jsonCd = jsonDouble(json, "forces", "cd");

        double simCd = report("cd").monitoredValue();
        double simCellsD = report("LLM_cell_count").monitoredValue();
        long simCells = (long) simCellsD;
        boolean simCellsWhole = !Double.isNaN(simCellsD) && !Double.isInfinite(simCellsD) && (double) simCells == simCellsD;
        long simIterations = sim.getSimulationIterator().getCurrentIteration();

        boolean cellsOk = setupCells != null && setupCells.longValue() == jsonCells
            && simCellsWhole && simCells == jsonCells;
        boolean iterationsOk = setupIterations != null && setupIterations.longValue() == jsonIterations
            && simIterations == jsonIterations;

        StringBuilder sb = new StringBuilder();
        sb.append("{\n");
        sb.append("  \"iterations\": {\"setup_txt\": ").append(setupIterations == null ? "null" : setupIterations.toString())
          .append(", \"summary_json\": ").append(jsonIterations)
          .append(", \"sim_report\": ").append(simIterations).append("},\n");
        sb.append("  \"cd\": {\"setup_txt\": ").append(setupCd == null ? "null" : num(setupCd.doubleValue()))
          .append(", \"summary_json\": ").append(num(jsonCd))
          .append(", \"sim_report\": ").append(num(simCd)).append("},\n");
        sb.append("  \"cells\": {\"setup_txt\": ").append(setupCells == null ? "null" : setupCells.toString())
          .append(", \"summary_json\": ").append(jsonCells)
          .append(", \"sim_report\": ").append(simCellsWhole ? Long.toString(simCells) : "null").append("},\n");
        sb.append(planesStalenessJson());
        sb.append("  \"enforced\": {\"cells\": true, \"iterations\": true, \"cd\": false},\n");
        sb.append("  \"cells_equal\": ").append(cellsOk).append(",\n");
        sb.append("  \"iterations_equal\": ").append(iterationsOk).append(",\n");
        sb.append("  \"written_by\": \"output_exporter\"\n");
        sb.append("}\n");
        File out = new File(pointDir, "staleness.json");
        writeTextFile(out, sb.toString());
        log(rel(out) + " iterations " + setupIterations + "/" + jsonIterations + "/" + simIterations
            + " cd " + setupCd + "/" + num(jsonCd) + " cells " + setupCells + "/" + jsonCells + "/"
            + (simCellsWhole ? Long.toString(simCells) : "null"));

        if (!cellsOk || !iterationsOk) {
            String detail = "cells setup_txt=" + setupCells + " summary_json=" + jsonCells
                + " sim_report=" + (simCellsWhole ? Long.toString(simCells) : num(simCellsD))
                + ", iterations setup_txt=" + setupIterations + " summary_json=" + jsonIterations
                + " sim_report=" + simIterations;
            log("staleness: FAIL " + detail);
            throw new RuntimeException("output_exporter: staleness check failed, " + detail + ".");
        }
        log("staleness: cells and iterations ok");
    }

    private void checkStalenessCase(File setup) {
        List<String> s = readLines(setup);
        Long setupIterations = setupIterations(s);
        Long setupCells = setupCells(s);
        long simIterations = sim.getSimulationIterator().getCurrentIteration();
        StringBuilder sb = new StringBuilder();
        sb.append("{\n");
        sb.append("  \"iterations\": {\"setup_txt\": ").append(setupIterations == null ? "null" : setupIterations.toString())
          .append(", \"summary_json\": null, \"sim_report\": ").append(simIterations).append("},\n");
        sb.append("  \"cells\": {\"setup_txt\": ").append(setupCells == null ? "null" : setupCells.toString())
          .append(", \"summary_json\": null, \"sim_report\": null},\n");
        sb.append(planesStalenessJson());
        sb.append("  \"enforced\": {\"cells\": false, \"iterations\": false, \"cd\": false},\n");
        sb.append("  \"summary_json\": \"case macro\",\n");
        sb.append("  \"written_by\": \"output_exporter\"\n");
        sb.append("}\n");
        File out = new File(pointDir, "staleness.json");
        writeTextFile(out, sb.toString());
        log(rel(out) + " iterations " + setupIterations + "/" + simIterations + " cells " + setupCells
            + " (summary.json of the case macro: nothing enforced)");
    }

    private String planesStalenessJson() {
        StringBuilder sb = new StringBuilder();
        sb.append("  \"planes\": {\n");
        for (int p = 0; p < stations.size(); p++) {
            Station st = stations.get(p);
            sb.append("    ").append(str(st.stem)).append(": {\"rows_written\": ").append(st.rowsWritten)
              .append(", \"rows_expected\": ").append(st.rowsExpected)
              .append(", \"missing_in_body\": ").append(st.missingInBody)
              .append(p == stations.size() - 1 ? "}\n" : "},\n");
        }
        sb.append("  },\n");
        return sb.toString();
    }

    // ================================================================= step 5: environment
    // SPEC 0.4, 4.2.1 (simulation-capsule, SPEC.md and tools/check_capsule.py): environment { solver,
    // version, build, platform, precision }, the last four copied from the Version: line of setup.txt
    // (PresentationVersion, ReleaseNumber, BuildArch; precision from BuildEnv, "-r8" at its end is
    // double, without it mixed). A value that is not on that line is written null and logged. solver
    // is not on it: it is the product name SPEC 4.2.1 fixes (ghb-spec04). No renders block: the images come from the same build as the run. The block takes
    // the place of environment_placeholder (or of the environment a previous session B wrote); every
    // other byte of summary.json is kept, so its number formatting is the one run_macro wrote.
    // With the case macro's summary.json, that file is read and left as it is; the copy written to the
    // point directory gets the block in place of either key or, with neither, as the last root key.
    private void writeEnvironment(File setup) {
        String line = null;
        int versionLines = 0;
        List<String> s = readLines(setup);
        for (int i = 0; i < s.size(); i++) {
            String t = s.get(i).trim();
            if (t.startsWith("Version:")) {
                versionLines++;
                if (line == null) {
                    line = t.substring("Version:".length()).trim();
                }
            }
        }
        if (line == null) {
            log("environment: setup.txt has no Version: line");
        } else if (versionLines > 1) {
            log("environment: setup.txt has " + versionLines + " Version: lines, the first is used");
        }
        Map<String, String> fields = new TreeMap<String, String>();
        if (line != null) {
            String[] segments = line.split(" \\| ", -1);
            for (int i = 0; i < segments.length; i++) {
                int colon = segments[i].indexOf(": ");
                if (colon > 0) {
                    String key = segments[i].substring(0, colon).trim();
                    String val = segments[i].substring(colon + 2).trim();
                    if (val.length() > 0 && !fields.containsKey(key)) {
                        fields.put(key, val);
                    }
                }
            }
        }

        StringBuilder block = new StringBuilder();
        block.append(str("environment")).append(": {\n");
        for (int k = 0; k < ENVIRONMENT_KEYS.length; k++) {
            String field = ENVIRONMENT_FIELDS[k];
            String v = field == null ? ENVIRONMENT_SOLVER : fields.get(field);
            if (v != null && "precision".equals(ENVIRONMENT_KEYS[k])) {
                v = v.endsWith("-r8") ? "double" : "mixed";
            }
            if (v == null) {
                log("environment." + ENVIRONMENT_KEYS[k] + " null: " + field + " not on the Version: line");
            }
            block.append("    ").append(str(ENVIRONMENT_KEYS[k])).append(": ").append(str(v))
              .append(k == ENVIRONMENT_KEYS.length - 1 ? "\n" : ",\n");
        }
        block.append("  }");

        File summary = new File(pointDir, SUMMARY_NAME);
        String json = new String(readBytes(caseSummary != null ? caseSummary : summary), StandardCharsets.UTF_8);
        int root = json.indexOf('{');
        String key = ENVIRONMENT_PLACEHOLDER;
        int at = root < 0 ? -1 : keyValueStart(json, root, key);
        if (at < 0) {
            key = "environment";
            at = root < 0 ? -1 : keyValueStart(json, root, key);
        }
        if (at < 0 && caseSummary != null && root >= 0) {
            int end = matchingBrace(json, root);
            if (end < 0) {
                throw new RuntimeException("output_exporter: " + SUMMARY_NAME + " of the case macro is not an object.");
            }
            int last = end - 1;
            while (last > root && Character.isWhitespace(json.charAt(last))) {
                last--;
            }
            String out = json.substring(0, last + 1) + (last == root ? "\n  " : ",\n  ") + block + "\n"
                + json.substring(end);
            String check = jsonScalar(out, "environment", "platform");
            writeTextFile(summary, out);
            log(rel(summary) + " written: " + SUMMARY_NAME + " of the case macro plus environment (platform " + check + ")");
            return;
        }
        if (at < 0) {
            throw new RuntimeException("output_exporter: summary.json has neither '" + ENVIRONMENT_PLACEHOLDER
                + "' nor 'environment' at the root.");
        }
        int start = json.lastIndexOf(str(key), at);
        int open = at;
        while (open < json.length() && Character.isWhitespace(json.charAt(open))) {
            open++;
        }
        int close = open < json.length() && json.charAt(open) == '{' ? matchingBrace(json, open) : -1;
        if (start < 0 || close < 0) {
            throw new RuntimeException("output_exporter: summary.json '" + key + "' is not an object.");
        }
        String out = json.substring(0, start) + block + json.substring(close + 1);
        String check = jsonScalar(out, "environment", "platform");
        writeTextFile(summary, out);
        log(rel(summary) + " " + key + " replaced by environment (platform " + check + ")"
            + (caseSummary != null ? ", from " + SUMMARY_NAME + " of the case macro" : ""));
    }

    // Index of the '}' closing the object that opens at 'open', strings skipped, or -1.
    private static int matchingBrace(String s, int open) {
        int depth = 0;
        boolean inStr = false;
        for (int i = open; i < s.length(); i++) {
            char c = s.charAt(i);
            if (inStr) {
                if (c == '\\') {
                    i++;
                } else if (c == '"') {
                    inStr = false;
                }
            } else if (c == '"') {
                inStr = true;
            } else if (c == '{' || c == '[') {
                depth++;
            } else if (c == '}' || c == ']') {
                depth--;
                if (depth == 0) {
                    return c == '}' ? i : -1;
                }
            }
        }
        return -1;
    }

    // "Iterations: N" in the SOLUTION block the trim writes last.
    private static Long setupIterations(List<String> s) {
        int start = indexOfLine(s, "SOLUTION", 0);
        if (start < 0) {
            return null;
        }
        for (int i = start + 1; i < s.size(); i++) {
            String t = s.get(i).trim();
            if (t.startsWith("Iterations:")) {
                return parseLongOrNull(firstToken(t.substring("Iterations:".length())));
            }
        }
        return null;
    }

    // "Cells: N" of the region node card.body.fluid_region.name inside the "--- Representations ---" section. The trim
    // writes the region's properties right after its node line. Missing is a hard failure.
    private Long setupCells(List<String> s) {
        int start = indexOfLine(s, "--- Representations ---", 0);
        if (start < 0) {
            throw new RuntimeException("output_exporter: setup.txt has no 'Representations' section; cells anchor unreadable.");
        }
        boolean inFluid = false;
        for (int i = start + 1; i < s.size(); i++) {
            String t = s.get(i).trim();
            if (t.startsWith("--- ")) {
                break;
            }
            if (t.equals(fluidRegion)) {
                inFluid = true;
                continue;
            }
            if (inFluid && t.startsWith("Cells:")) {
                Long v = parseLongOrNull(firstToken(t.substring("Cells:".length())));
                if (v == null) {
                    throw new RuntimeException("output_exporter: setup.txt cells anchor is not an integer: '" + t + "'.");
                }
                return v;
            }
        }
        throw new RuntimeException("output_exporter: setup.txt has no 'Cells:' line under region '" + fluidRegion
            + "' in 'Representations'.");
    }

    // A "Value: <number>" property under the report node "cd" in "--- Reports ---". The published
    // trims seen so far list report definitions and no value, so null is the expected result; it is
    // recorded, not enforced.
    private static Double setupCd(List<String> s) {
        int start = indexOfLine(s, "--- Reports ---", 0);
        if (start < 0) {
            return null;
        }
        boolean inCd = false;
        for (int i = start + 1; i < s.size(); i++) {
            String t = s.get(i).trim();
            if (t.startsWith("--- ")) {
                break;
            }
            boolean isNode = t.length() > 0 && t.indexOf(": ") < 0 && !t.endsWith(":");
            if (isNode) {
                if (inCd) {
                    break;
                }
                inCd = t.equals("cd");
                continue;
            }
            if (inCd && t.startsWith("Value:")) {
                String tok = firstToken(t.substring("Value:".length()));
                try {
                    return Double.valueOf(Double.parseDouble(tok));
                } catch (NumberFormatException e) {
                    return null;
                }
            }
        }
        return null;
    }

    private static int indexOfLine(List<String> s, String exact, int from) {
        for (int i = from; i < s.size(); i++) {
            if (s.get(i).trim().equals(exact)) {
                return i;
            }
        }
        return -1;
    }

    private static String firstToken(String v) {
        String t = v.trim();
        int sp = t.indexOf(' ');
        return sp >= 0 ? t.substring(0, sp) : t;
    }

    private static Long parseLongOrNull(String v) {
        try {
            return Long.valueOf(Long.parseLong(v));
        } catch (NumberFormatException e) {
            return null;
        }
    }

    // ---- summary.json: a scalar at depth one of a top-level block. Enough for the file run_macro
    // writes; not a general JSON parser.
    private long jsonLong(String json, String block, String key) {
        String raw = jsonScalar(json, block, key);
        try {
            return Long.parseLong(raw);
        } catch (NumberFormatException e) {
            throw new RuntimeException("output_exporter: summary.json " + block + "." + key
                + " is not an integer: '" + raw + "'.");
        }
    }

    private double jsonDouble(String json, String block, String key) {
        String raw = jsonScalar(json, block, key);
        if ("null".equals(raw)) {
            return Double.NaN;
        }
        try {
            return Double.parseDouble(raw);
        } catch (NumberFormatException e) {
            throw new RuntimeException("output_exporter: summary.json " + block + "." + key
                + " is not a number: '" + raw + "'.");
        }
    }

    // A string scalar with no escapes in it (convergence.status is one word of an enum).
    private String jsonString(String json, String block, String key) {
        String raw = jsonScalar(json, block, key);
        if (raw.length() < 2 || raw.charAt(0) != '"' || raw.charAt(raw.length() - 1) != '"'
            || raw.indexOf('\\') >= 0) {
            throw new RuntimeException("output_exporter: summary.json " + block + "." + key
                + " is not a plain string: '" + raw + "'.");
        }
        return raw.substring(1, raw.length() - 1);
    }

    private String jsonScalar(String json, String block, String key) {
        int root = json.indexOf('{');
        int b = root < 0 ? -1 : keyValueStart(json, root, block);
        while (b >= 0 && b < json.length() && Character.isWhitespace(json.charAt(b))) {
            b++;
        }
        if (b < 0 || b >= json.length() || json.charAt(b) != '{') {
            throw new RuntimeException("output_exporter: summary.json has no block '" + block + "'.");
        }
        int v = keyValueStart(json, b, key);
        if (v < 0) {
            throw new RuntimeException("output_exporter: summary.json has no key '" + block + "." + key + "'.");
        }
        int e = v;
        while (e < json.length() && json.charAt(e) != ',' && json.charAt(e) != '}' && json.charAt(e) != '\n') {
            e++;
        }
        return json.substring(v, e).trim();
    }

    // Index just past the ':' of "key" at depth one of the object opening at 'open', or -1.
    private static int keyValueStart(String s, int open, String key) {
        int depth = 0;
        boolean inStr = false;
        int strStart = -1;
        for (int i = open; i < s.length(); i++) {
            char c = s.charAt(i);
            if (inStr) {
                if (c == '\\') {
                    i++;
                } else if (c == '"') {
                    inStr = false;
                    if (depth == 1 && s.substring(strStart + 1, i).equals(key)) {
                        int j = i + 1;
                        while (j < s.length() && Character.isWhitespace(s.charAt(j))) {
                            j++;
                        }
                        if (j < s.length() && s.charAt(j) == ':') {
                            return j + 1;
                        }
                    }
                }
                continue;
            }
            if (c == '"') {
                inStr = true;
                strStart = i;
            } else if (c == '{' || c == '[') {
                depth++;
            } else if (c == '}' || c == ']') {
                depth--;
                if (depth == 0) {
                    return -1;
                }
            }
        }
        return -1;
    }

    // ================================================================= generic JSON read
    // Copied from manifest_writer.java (JsonReader family), used here for card.json: objects become
    // LinkedHashMap (key order kept), arrays ArrayList, strings String, numbers JsonNumber (raw text
    // kept, so an integer stays an integer), true/false Boolean, null JSON_NULL. Anything malformed throws with the file name and offset.
    private static final class JsonNumber {
        final String raw;

        JsonNumber(String raw) {
            this.raw = raw;
        }
    }

    private static final class JsonReader {
        private final String s;
        private final String name;
        private int i;

        JsonReader(String s, String name) {
            this.s = s;
            this.name = name;
        }

        Object document() {
            Object v = value();
            skip();
            if (i != s.length()) {
                throw error("trailing text");
            }
            return v;
        }

        private RuntimeException error(String what) {
            return new RuntimeException("output_exporter: " + name + " is not valid JSON (" + what + " at offset " + i + ").");
        }

        private void skip() {
            while (i < s.length() && Character.isWhitespace(s.charAt(i))) {
                i++;
            }
        }

        private Object value() {
            skip();
            if (i >= s.length()) {
                throw error("unexpected end");
            }
            char c = s.charAt(i);
            if (c == '{') {
                return object();
            }
            if (c == '[') {
                return array();
            }
            if (c == '"') {
                return string();
            }
            if (s.startsWith("true", i)) {
                i += 4;
                return Boolean.TRUE;
            }
            if (s.startsWith("false", i)) {
                i += 5;
                return Boolean.FALSE;
            }
            if (s.startsWith("null", i)) {
                i += 4;
                return JSON_NULL;
            }
            return number();
        }

        private Map<String, Object> object() {
            Map<String, Object> m = new LinkedHashMap<String, Object>();
            i++;
            skip();
            if (i < s.length() && s.charAt(i) == '}') {
                i++;
                return m;
            }
            while (true) {
                skip();
                if (i >= s.length() || s.charAt(i) != '"') {
                    throw error("expected a key");
                }
                String k = string();
                skip();
                if (i >= s.length() || s.charAt(i) != ':') {
                    throw error("expected ':'");
                }
                i++;
                if (m.containsKey(k)) {
                    throw error("duplicate key '" + k + "'");
                }
                m.put(k, value());
                skip();
                if (i < s.length() && s.charAt(i) == ',') {
                    i++;
                    continue;
                }
                if (i < s.length() && s.charAt(i) == '}') {
                    i++;
                    return m;
                }
                throw error("expected ',' or '}'");
            }
        }

        private List<Object> array() {
            List<Object> l = new ArrayList<Object>();
            i++;
            skip();
            if (i < s.length() && s.charAt(i) == ']') {
                i++;
                return l;
            }
            while (true) {
                l.add(value());
                skip();
                if (i < s.length() && s.charAt(i) == ',') {
                    i++;
                    continue;
                }
                if (i < s.length() && s.charAt(i) == ']') {
                    i++;
                    return l;
                }
                throw error("expected ',' or ']'");
            }
        }

        private String string() {
            StringBuilder sb = new StringBuilder();
            i++;
            while (i < s.length()) {
                char c = s.charAt(i++);
                if (c == '"') {
                    return sb.toString();
                }
                if (c != '\\') {
                    sb.append(c);
                    continue;
                }
                if (i >= s.length()) {
                    break;
                }
                char e = s.charAt(i++);
                if (e == 'u') {
                    if (i + 4 > s.length()) {
                        throw error("short \\u escape");
                    }
                    try {
                        sb.append((char) Integer.parseInt(s.substring(i, i + 4), 16));
                    } catch (NumberFormatException ex) {
                        throw error("bad \\u escape");
                    }
                    i += 4;
                } else if (e == 'n') {
                    sb.append('\n');
                } else if (e == 'r') {
                    sb.append('\r');
                } else if (e == 't') {
                    sb.append('\t');
                } else if (e == 'b') {
                    sb.append('\b');
                } else if (e == 'f') {
                    sb.append('\f');
                } else if (e == '"' || e == '\\' || e == '/') {
                    sb.append(e);
                } else {
                    throw error("bad escape");
                }
            }
            throw error("unterminated string");
        }

        private JsonNumber number() {
            int start = i;
            while (i < s.length() && "+-0123456789.eE".indexOf(s.charAt(i)) >= 0) {
                i++;
            }
            String raw = s.substring(start, i);
            if (raw.length() == 0) {
                throw error("unexpected character");
            }
            try {
                Double.parseDouble(raw);
            } catch (NumberFormatException e) {
                throw error("bad value '" + raw + "'");
            }
            return new JsonNumber(raw);
        }
    }

    private static Object parseJson(String text, String name) {
        return new JsonReader(text, name).document();
    }

    @SuppressWarnings("unchecked")
    private static Map<String, Object> asObject(Object o, String what) {
        if (!(o instanceof Map)) {
            throw new RuntimeException("output_exporter: " + what + " is not a JSON object.");
        }
        return (Map<String, Object>) o;
    }

    // Member at a path of object keys; missing throws with the dotted path.
    private static Object member(Map<String, Object> root, String file, String... path) {
        Object cur = root;
        String dotted = "";
        for (int k = 0; k < path.length; k++) {
            dotted = k == 0 ? path[k] : dotted + "." + path[k];
            Map<String, Object> m = asObject(cur, file + " " + (k == 0 ? "root" : dotted.substring(0, dotted.lastIndexOf('.'))));
            if (!m.containsKey(path[k])) {
                throw new RuntimeException("output_exporter: " + file + " has no '" + dotted + "'.");
            }
            cur = m.get(path[k]);
        }
        return cur;
    }

    private static long requireLong(Map<String, Object> root, String file, String... path) {
        Object v = member(root, file, path);
        String dotted = String.join(".", path);
        if (!(v instanceof JsonNumber)) {
            throw new RuntimeException("output_exporter: " + file + " " + dotted + " is not a number.");
        }
        try {
            return Long.parseLong(((JsonNumber) v).raw);
        } catch (NumberFormatException e) {
            throw new RuntimeException("output_exporter: " + file + " " + dotted + " is not an integer: '"
                + ((JsonNumber) v).raw + "'.");
        }
    }

    private static String requireString(Map<String, Object> root, String file, String... path) {
        Object v = member(root, file, path);
        if (!(v instanceof String)) {
            throw new RuntimeException("output_exporter: " + file + " " + String.join(".", path) + " is not a string.");
        }
        return (String) v;
    }

    private static double requireDouble(Map<String, Object> root, String file, String... path) {
        Object v = member(root, file, path);
        if (!(v instanceof JsonNumber)) {
            throw new RuntimeException("output_exporter: " + file + " " + String.join(".", path) + " is not a number.");
        }
        return Double.parseDouble(((JsonNumber) v).raw);
    }

    @SuppressWarnings("unchecked")
    private static List<Object> requireList(Map<String, Object> root, String file, String... path) {
        Object v = member(root, file, path);
        if (!(v instanceof List)) {
            throw new RuntimeException("output_exporter: " + file + " " + String.join(".", path) + " is not an array.");
        }
        return (List<Object>) v;
    }

    private static long integerOf(Object v, String what) {
        if (v instanceof JsonNumber) {
            try {
                return Long.parseLong(((JsonNumber) v).raw);
            } catch (NumberFormatException e) {
                // falls through to the throw
            }
        }
        throw new RuntimeException("output_exporter: " + CARD_NAME + " " + what + " is not an integer.");
    }

    private static double[] doubles(List<Object> l, int n, String what) {
        if (l.size() != n) {
            throw new RuntimeException("output_exporter: " + CARD_NAME + " " + what + " has " + l.size()
                + " entries, expected " + n + ".");
        }
        double[] a = new double[n];
        for (int i = 0; i < n; i++) {
            if (!(l.get(i) instanceof JsonNumber)) {
                throw new RuntimeException("output_exporter: " + CARD_NAME + " " + what + "[" + i + "] is not a number.");
            }
            a[i] = Double.parseDouble(((JsonNumber) l.get(i)).raw);
        }
        return a;
    }

    // ================================================================= logging / files
    private void log(String s) {
        sim.println("output_exporter: " + s);
        if (runLog != null) {
            appendLine(runLog, LOG_PREFIX + s);
        }
    }

    // One FAIL line per run; the exception is rethrown by the caller. Before the point is resolved
    // there is no run_log.txt to write to, so the reason goes to the output window only.
    private void fail(RuntimeException e) {
        String reason = scrub(String.valueOf(e.getMessage())).replace('\n', ' ').replace('\r', ' ');
        sim.println("output_exporter: FAIL " + reason);
        if (runLog != null) {
            try {
                appendLine(runLog, LOG_PREFIX + "FAIL " + reason);
            } catch (RuntimeException ignored) {
                // the original failure is the one to report
            }
        }
    }

    // Replaces the session directory's absolute path with "." so no absolute path reaches the log.
    private String scrub(String s) {
        if (sessionBase == null || s == null) {
            return s;
        }
        String abs = sessionBase.getAbsolutePath();
        return abs.length() == 0 ? s : s.replace(abs, ".");
    }

    // Path relative to the point directory when inside it, else to the session directory.
    private String rel(File f) {
        String abs = f.getAbsolutePath();
        if (pointDir != null) {
            String c = pointDir.getAbsolutePath() + File.separator;
            if (abs.startsWith(c)) {
                return abs.substring(c.length()).replace('\\', '/');
            }
        }
        if (sessionBase != null) {
            String b = sessionBase.getAbsolutePath() + File.separator;
            if (abs.startsWith(b)) {
                return abs.substring(b.length()).replace('\\', '/');
            }
        }
        return f.getName();
    }

    private static String four(long n) {
        String s = Long.toString(n);
        while (s.length() < 4) {
            s = "0" + s;
        }
        return s;
    }

    private static String num(double v) {
        if (Double.isNaN(v) || Double.isInfinite(v)) {
            return "null";
        }
        return Double.toString(v);
    }

    private List<String> readLines(File f) {
        List<String> out = new ArrayList<String>();
        BufferedReader r = null;
        try {
            r = new BufferedReader(new InputStreamReader(new FileInputStream(f), StandardCharsets.UTF_8));
            String line;
            while ((line = r.readLine()) != null) {
                out.add(line);
            }
        } catch (Exception e) {
            throw new RuntimeException("output_exporter: could not read '" + rel(f) + "'.");
        } finally {
            if (r != null) {
                try {
                    r.close();
                } catch (Exception ignored) {
                    // nothing to do
                }
            }
        }
        return out;
    }

    // The file as bytes, line endings untouched (summary.json is rewritten byte for byte but one block).
    private byte[] readBytes(File f) {
        FileInputStream in = null;
        try {
            in = new FileInputStream(f);
            ByteArrayOutputStream buf = new ByteArrayOutputStream();
            byte[] chunk = new byte[65536];
            int n;
            while ((n = in.read(chunk)) > 0) {
                buf.write(chunk, 0, n);
            }
            return buf.toByteArray();
        } catch (Exception e) {
            throw new RuntimeException("output_exporter: could not read '" + rel(f) + "'.");
        } finally {
            if (in != null) {
                try {
                    in.close();
                } catch (Exception ignored) {
                    // nothing to do
                }
            }
        }
    }

    private String readText(File f) {
        List<String> lines = readLines(f);
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < lines.size(); i++) {
            sb.append(lines.get(i)).append('\n');
        }
        return sb.toString();
    }

    private void writeTextFile(File f, String content) {
        BufferedWriter w = null;
        try {
            w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(f), StandardCharsets.UTF_8));
            w.write(content);
        } catch (Exception e) {
            throw new RuntimeException("output_exporter: could not write '" + rel(f) + "'.");
        } finally {
            if (w != null) {
                try {
                    w.close();
                } catch (Exception ignored) {
                    // nothing to do
                }
            }
        }
    }

    private void appendLine(File f, String line) {
        BufferedWriter w = null;
        try {
            w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(f, true), StandardCharsets.UTF_8));
            w.write(line);
            w.write('\n');
        } catch (Exception e) {
            throw new RuntimeException("output_exporter: could not append to '" + rel(f) + "'.");
        } finally {
            if (w != null) {
                try {
                    w.close();
                } catch (Exception ignored) {
                    // nothing to do
                }
            }
        }
    }
}
