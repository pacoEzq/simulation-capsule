// output_exporter.java -- Simcenter STAR-CCM+ 2606 macro, run on a solved .sim.
// Reads card.json (session directory, else the .sim directory) and summary.json; resolves every
// object by name and saves nothing.
// Writes under work/<card.body.alias>/: planes/*.csv and plane_<stem>.png per station, views/*.png,
// render.json, card.json, setup.txt, staleness.json, and summary.json with its environment block.
// SPEC 0.20: 3.3, 3.6, 4.1, 4.2, 4.2.1.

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
import java.util.Collections;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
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
import star.base.report.MaxReport;
import star.base.report.Report;
import star.common.FieldFunction;
import star.common.Region;
import star.common.ScalarGlobalParameter;
import star.common.Simulation;
import star.common.SimulationSummaryReporter;
import star.common.StarMacro;
import star.common.XyzInternalTable;
import star.vis.AnnotationProp;
import star.vis.Light;
import star.vis.AutoRangeMode;
import star.vis.BackgroundColorMode;
import star.vis.ClipMode;
import star.vis.Legend;
import star.vis.LookupTableManager;
import star.vis.ParallelScale;
import star.vis.PartDisplayer;
import star.vis.PointPart;
import star.vis.LookupTable;
import star.vis.ScalarDisplayer;
import star.vis.ScalarFillMode;
import star.vis.Scene;
import star.vis.SolidBackgroundColor;
import star.vis.UserLookupTable;
import star.vis.VisProjectionMode;
import star.vis.DisplayerVisibilityOverride;

public class output_exporter extends StarMacro {

    private static final String CARD_NAME = "card.json";
    private static final String LOG_PREFIX = "exporter: ";
    private static final String WORK_DIR = "work";
    private static final Object JSON_NULL = new Object();

    private static final String[] COORD_COLUMNS = { "x_D", "y_D", "z_D" };
    private static final double COORD_TOL = 1.0e-6;

    private static final int VIEW_MAGNIFICATION = 1;
    private static final double VIEW_ASPECT = 1024.0 / 739.0;
    private static final double[] SCENE_BACKGROUND = { 0xf2 / 255.0, 0xf2 / 255.0, 0xf2 / 255.0 };
    private static final double[] DISPLAYER_LIGHTING = { 1.0, 0.0, 0.0, 0.0 };
    private static final String DEFAULT_COLORMAP = "viridis";

    private static final long FRESHNESS_SLACK_MS = 2000L;

    private static final String PLANE_SCENE = "LLM_plane_";
    private static final String AXIS_PROBE = "LLM_probe_axis_x2D";
    private static final double[] AXIS_PROBE_D = { 2.0, 0.0, 0.0 };
    private static final String PLANE_DISP = "LLM_disp_plane_";
    private static final String PLANE_BODY = "LLM_body_plane_";

    private static final String SUMMARY_NAME = "summary.json";

    private static final String NEW_SCALAR = "Scalar 1";
    private static final String NEW_OUTLINE = "Outline 1";
    private static final String COLOR_BAR_LABEL_FORMAT = "%.2f";

    private static final Set<String> IMPORTABLE_COLORMAPS = new HashSet<String>(Arrays.asList(
        "viridis", "cividis", "inferno", "magma"));
    private static final String COLORMAP_DIR = "colormaps";

    private static final String[] ENVIRONMENT_KEYS = { "solver", "version", "build", "platform", "precision" };
    private static final String[] ENVIRONMENT_FIELDS = { null, "PresentationVersion", "ReleaseNumber", "BuildArch", "BuildEnv" };
    private static final String ENVIRONMENT_SOLVER = "Simcenter STAR-CCM+";
    private static final String ENVIRONMENT_PLACEHOLDER = "environment_placeholder";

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

    private static final Set<String> REDACT_KEYS = new HashSet<String>(Arrays.asList(
        "Hosts", "Host", "Hostname", "User", "User Name"
    ));

    private Simulation sim;
    private long startMillis;
    private File sessionBase;
    private File cardFile;
    private File pointDir;
    private File runLog;
    private String nnnn;
    private long reTarget;

    private String alias;
    private String groupSymbol;
    private String fluidRegion;
    private String colormap;
    private boolean colormapImported;
    private String colormapFrom;
    private boolean twoD;
    private Double halfWidth;
    private String unitParameter = "D";
    private double cameraScale = 1.0;
    private boolean cameraScaleResolved;
    private String formationFields;
    private String regimeKind;
    private final List<String> bodyBoundaries = new ArrayList<String>();
    private final Map<String, Boolean> planeCreate = new LinkedHashMap<String, Boolean>();
    private final List<String> referenceKeys = new ArrayList<String>();
    private final List<Station> stations = new ArrayList<Station>();
    private final List<View> views = new ArrayList<View>();

    private File caseSummary;

    private String status;
    private long iterations;

    private static final class Station {
        String stem;
        String imageField;
        double value;
        int[] grid;
        double[] origin;
        double spacing;
        int rowsExpected;
        int[] axes;
        String[] columns;
        int rowsWritten;
        int missingInBody;
        boolean lines;
        boolean vertexData;
        Camera camera;
    }

    private static final class View {
        String file;
        String scene;
        String displayer;
        String field;
        String parts;
        String[] partNames;
        double[] range;
        Camera camera;
        boolean create;
        String stem;
        String rangeText;
        String orientation;
        String question;
        Integer levels;
        boolean fillNode;
        String formation;
        Boolean axes;
    }

    private static final class Camera {
        double[] focal;
        double[] position;
        double[] viewUp;
        double scale;
    }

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
        Object cm = body.get("colormap");
        if (cm == null || cm == JSON_NULL) {
            colormap = DEFAULT_COLORMAP;
            log(CARD_NAME + " body.colormap absent: default '" + DEFAULT_COLORMAP + "'");
        } else {
            colormap = requireString(card, CARD_NAME, "body", "colormap");
        }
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

    private void copyCard() {
        File out = new File(pointDir, CARD_NAME);
        try {
            Files.copy(cardFile.toPath(), out.toPath(), StandardCopyOption.REPLACE_EXISTING);
        } catch (Exception e) {
            throw new RuntimeException("output_exporter: could not copy '" + CARD_NAME + "' to '" + rel(out) + "'.");
        }
        log(rel(out) + " copied bytes=" + out.length());
    }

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
            runLog = new File(dir, "run_log.txt");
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

    // RegionManager.getObject may throw or return null on a missing name; both count as absent.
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

    // getFunction returns a NullFieldFunction, not null, for a name that does not exist.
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

    // A section of a 2D region holds no data, so in 2D the fluid region itself is painted.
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

    private void checkObjects() {
        Region fluid = region(fluidRegion);
        twoD = isTwoDimensional(fluid);
        log("region '" + fluidRegion + "' is " + (twoD ? "2D: line probes grid_<stem>_rNN, section_<stem> painted as the region"
            : "3D"));
        if (!stations.isEmpty()) {
            for (int i = 0; i < COORD_COLUMNS.length; i++) {
                fieldFunction(COORD_COLUMNS[i]);
            }
        }
        if (caseSummary == null) {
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

    private static RuntimeException named(String kind, String name, RuntimeException e) {
        String m = String.valueOf(e.getMessage());
        if (m.startsWith("output_exporter: ")) {
            m = m.substring("output_exporter: ".length());
        }
        return new RuntimeException("output_exporter: " + kind + " '" + name + "': " + m);
    }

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

            t.setRepresentation(sim.getRepresentationManager().getDefaultFvRepresentation());
            if (!t.getExtractVertexData()) {
                t.setExtractVertexData(true);
                log(name + " data on vertices was off, set on");
            }

            File out = new File(planesDir, "plane_" + plane + "_raw.csv");
            try {
                t.extract();
                t.export(out.getAbsolutePath(), ",");
            } catch (RuntimeException e) {
                throw new RuntimeException("output_exporter: station '" + plane + "': export of '" + name + "' failed: "
                    + e.getMessage());
            }
            // TODO(unverified behaviour): Data on Vertices on = interpolated to nodes, off = value of the cell holding each node.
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

    // With D other than 1 m, probe node noise divided by D can split one lattice value at COORD_TOL.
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
            // getFillMode() returns an int in 2606, not the enum.
            log("view " + v.file + ": fill mode set to NODE_FILLED, reads back " + sd.getFillMode());
        }
        if (v.axes != null && v.axes.booleanValue()) {
            log("view " + v.file + ": card asks axes true, not drawn (SPEC 3.3: the orientation goes in the title)");
        }
    }

    private List<String> viewTitleGroups(View v) {
        List<String> g = new ArrayList<String>();
        g.add(caseGroup() + ", view " + v.stem + (v.orientation != null ? ", " + v.orientation : ""));
        g.add(v.field);
        g.add("fixed range " + v.rangeText + ", clamped");
        g.add(v.formation != null ? v.formation : formationGroup());
        return g;
    }

    private void requireNoGrayscaleField() {
        if ((!stations.isEmpty() || !views.isEmpty()) && CapsulePlate.GRAYSCALE.equals(colormap)) {
            throw new RuntimeException("output_exporter: card.body.colormap is '" + colormap + "' and the card has "
                + stations.size() + " plane(s) and " + views.size() + " view(s): SPEC 3.3 v2 allows no grayscale bar in "
                + "field images; choose another colormap.");
        }
    }

    private List<String> planeTitleGroups(Station st, String f, String seen, double lo, double hi) {
        List<String> g = new ArrayList<String>();
        g.add(caseGroup() + ", plane " + st.stem + " " + seen);
        g.add(f);
        g.add("range " + CapsulePlate.tick(lo) + " to " + CapsulePlate.tick(hi));
        g.add(formationGroup());
        return g;
    }

    private String caseGroup() {
        return "capsule_" + alias + (regimeKind != null ? ", " + regimeKind : "");
    }

    private String formationGroup() {
        return caseSummary != null ? formationFields : status + ", snapshot at iteration " + iterations;
    }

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
        sd.setFillMode(ScalarFillMode.NODE_FILLED);
        // Setting the function resets a manual range, so it goes first.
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
        if (!lut.equals(legend.getLookupTable())) {
            legend.setLookupTable(lut);
        }
        Object map = colormapRead(legend);
        if (!colormap.equals(map)) {
            throw new RuntimeException("output_exporter: " + where + ": legend colormap reads back '"
                + (map instanceof String ? (String) map : ((Unexpected) map).text) + "', card.body.colormap is '"
                + colormap + "'.");
        }
    }

    // importLookupTables may name the new table "<name> 2".
    private void ensureColormap() {
        LookupTableManager mgr = sim.get(LookupTableManager.class);
        Set<String> before = lookupTableNames(mgr);
        if (!IMPORTABLE_COLORMAPS.contains(colormap) || before.contains(colormap)) {
            lookupTable(colormap);
            log("colormap '" + colormap + "': table of the .sim, not imported");
            return;
        }
        String rel = COLORMAP_DIR + "/" + colormap + ".colormap";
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

    private Set<String> lookupTableNames(LookupTableManager mgr) {
        Set<String> names = new HashSet<String>();
        for (Object o : mgr.getObjects()) {
            if (o instanceof NamedObject) {
                names.add(((NamedObject) o).getPresentationName());
            }
        }
        return names;
    }

    private String colormapJson() {
        return "{\"table\": " + str(colormap) + ", \"imported\": " + colormapImported + ", \"from\": "
            + (colormapFrom == null ? "null" : str(colormapFrom)) + "}";
    }

    private LookupTable lookupTable(String name) {
        Object o = sim.get(LookupTableManager.class).getObject(name);
        if (!(o instanceof LookupTable)) {
            throw new RuntimeException("output_exporter: lookup table '" + name + "' read as "
                + (o == null ? "null" : o.getClass().getName()) + ", not a LookupTable.");
        }
        return (LookupTable) o;
    }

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
            String values = st.vertexData ? "interpolated" : "cell";
            String valuesText = st.vertexData ? "values interpolated to the nodes" : "values of the cell holding each node";
            planesJson.append("    ").append(str(plane)).append(": {\"file\": ").append(str("planes/plane_" + plane + ".png"))
              .append(", \"part\": ").append(str("section_" + plane)).append(", \"scene\": ").append(str(sceneName))
              .append(", \"displayer\": ").append(str(PLANE_DISP + f)).append(", \"field\": ").append(str(f)).append(",\n");
            planesJson.append("      \"values\": ").append(str(values)).append(", \"values_text\": ").append(str(valuesText)).append(",\n");
            planesJson.append("      \"sampling\": {\"mode\": ").append(str(values))
              .append(", \"interpolation\": ").append(str(st.vertexData ? "cell values interpolated to the lattice nodes by the solver"
                  : "none: value of the cell holding each lattice node"))
              .append(", \"grid\": [").append(st.grid[0]).append(", ").append(st.grid[1]).append("]")
              .append(", \"origin_D\": [").append(num(st.origin[0])).append(", ").append(num(st.origin[1])).append("]")
              .append(", \"spacing_D\": ").append(num(st.spacing))
              .append(", \"axis\": ").append(str(COORD_COLUMNS[st.axes[2]].substring(0, 1))).append(", \"value_D\": ").append(num(st.value))
              .append(", \"resolution\": [").append(plate.fieldWidth).append(", ").append(plate.fieldHeight).append("]},\n");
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
        sb.append("  \"probes\": {").append(probesJson()).append("},\n");
        sb.append("  \"half_width\": ").append(halfWidth == null ? "null" : num(halfWidth.doubleValue())).append(",\n");
        sb.append("  \"written_by\": \"output_exporter\"\n");
        sb.append("}\n");
        File render = new File(pointDir, "render.json");
        writeTextFile(render, sb.toString());
        log(rel(render) + " written");
    }

    // A point probe takes the value of the cell containing the point; cell_centre_D is that cell's centroid.
    private String probesJson() {
        StringBuilder pj = new StringBuilder();
        int n = 0;
        for (Object o : sim.getPartManager().getObjects()) {
            if (!(o instanceof PointPart)) {
                continue;
            }
            PointPart probe = (PointPart) o;
            String name = probe.getPresentationName();
            if (!name.startsWith("LLM_probe_")) {
                continue;
            }
            DoubleVector pt = probe.getPoint();
            if (pt == null || pt.size() < 3) {
                throw new RuntimeException("output_exporter: probe '" + name + "' has no 3-component point.");
            }
            if (!cameraScaleResolved) {
                requireUnitD();
            }
            double[] p = { pt.get(0) / cameraScale, pt.get(1) / cameraScale, pt.get(2) / cameraScale };
            if (name.equals(AXIS_PROBE) && !nearTol(p, AXIS_PROBE_D, 1.0e-6)) {
                throw new RuntimeException("output_exporter: probe '" + name + "' reads " + Arrays.toString(p)
                    + " D, not " + Arrays.toString(AXIS_PROBE_D) + " D.");
            }
            double[] c = cellCentreD(probe, name);
            pj.append(n == 0 ? "\n" : ",\n").append("    ").append(str(name.substring("LLM_probe_".length())))
              .append(": {\"part\": ").append(str(name))
              .append(", \"x_D\": ").append(num(p[0])).append(", \"y_D\": ").append(num(p[1]))
              .append(", \"z_D\": ").append(num(p[2]))
              .append(", \"sampling\": \"cell\", \"cell_centre_D\": [").append(num(c[0])).append(", ")
              .append(num(c[1])).append(", ").append(num(c[2])).append("]}");
            n++;
            log("probe " + name + " at " + Arrays.toString(p) + " D, sampling cell, cell centre "
                + Arrays.toString(c) + " D");
        }
        return n == 0 ? "" : pj.append("\n  ").toString();
    }

    private double[] cellCentreD(PointPart probe, String name) {
        FieldFunction f = fieldFunction("Centroid");
        String tmp = "xtr_tmp_centroid_" + name;
        if (sim.getReportManager().hasObject(tmp) != null) {
            throw new RuntimeException("output_exporter: temporary report '" + tmp + "' already in the simulation.");
        }
        MaxReport r = sim.getReportManager().createReport(MaxReport.class);
        double[] c = new double[3];
        try {
            r.setPresentationName(tmp);
            r.getParts().addPart((NamedObject) probe);
            for (int i = 0; i < 3; i++) {
                r.setFieldFunction(f.getComponentFunction(i));
                c[i] = r.monitoredValue() / cameraScale;
                if (Double.isNaN(c[i]) || Double.isInfinite(c[i])) {
                    throw new RuntimeException("output_exporter: Centroid[" + i + "] over '" + name + "' reads " + c[i] + ".");
                }
            }
        } finally {
            sim.getReportManager().removeObjects(Collections.singletonList(r));
        }
        if (sim.getReportManager().hasObject(tmp) != null) {
            throw new RuntimeException("output_exporter: temporary report '" + tmp + "' still in the simulation after removal.");
        }
        return c;
    }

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
        sd.setFillMode(ScalarFillMode.NODE_FILLED);
        // Setting the function resets a manual range, so it goes first.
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
        Object ff = sd.getScalarDisplayQuantity().getFieldFunction();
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

    // ParallelScale is half the viewport height in model units.
    private static final class PlaneFit {
        Camera camera;
        double aspect;
        String seen;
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

    private static double[] displayedRange(ScalarDisplayer sd, String dispName) {
        Object r = vector(sd.getScalarDisplayQuantity().getRange(), 2);
        if (!(r instanceof double[])) {
            throw new RuntimeException("output_exporter: displayer '" + dispName + "': range read as " + r
                + ", not two numbers; the colorbar band cannot be labelled.");
        }
        return (double[]) r;
    }

    // A SOLID background prints exactly SCENE_BACKGROUND.
    private void prepareFieldScene(Scene sc, String sceneName, ScalarDisplayer sd) {
        sc.setBackgroundColorMode(BackgroundColorMode.SOLID);
        SolidBackgroundColor bg = sc.getSolidBackgroundColor();
        bg.setColor(new DoubleVector(SCENE_BACKGROUND));
        sc.setAxesVisible(false);
        sd.getLegend().setVisible(false);
        int hidden = 0;
        for (Object o : sc.getAnnotationPropManager().getObjects()) {
            if (o instanceof AnnotationProp) {
                ((AnnotationProp) o).setVisible(false);
                hidden++;
            }
        }
        // Lights off leave the ambient term; lighting [1,0,0,0] gives the exact colormap colour.
        int unlit = 0;
        for (Light light : sc.getLightManager().getObjects()) {
            light.setEnabled(false);
            unlit++;
        }
        sd.setLighting(new DoubleVector(DISPLAYER_LIGHTING));
        Object lit = vector(sd.getLighting(), DISPLAYER_LIGHTING.length);
        if (!(lit instanceof double[]) || !Arrays.equals((double[]) lit, DISPLAYER_LIGHTING)) {
            throw new RuntimeException("output_exporter: scene " + sceneName + ": displayer lighting read back as "
                + (lit instanceof double[] ? Arrays.toString((double[]) lit) : lit) + " after setting "
                + Arrays.toString(DISPLAYER_LIGHTING) + " (ambient, diffuse, specular, specular power).");
        }
        log("scene " + sceneName + ": background " + CapsulePlate.BACKGROUND_HEX + ", axes off, legend off, "
            + hidden + " annotation(s) hidden, " + unlit + " light(s) off, displayer lighting "
            + Arrays.toString(DISPLAYER_LIGHTING));
    }

    private CapsulePlate printPlate(Scene sc, String sceneName, String where, double aspect, List<String> groups,
                                    String key, double lo, double hi, File out, boolean checkFit) {
        CapsulePlate plate = CapsulePlate.layout(aspect, groups, key, lo, hi);
        File field = new File(out.getParentFile(), out.getName() + ".field.png");
        try {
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

    private String layoutJson() {
        return "{\"template\": \"B\", \"long_edge\": " + CapsulePlate.LONG_EDGE + ", \"margin\": " + CapsulePlate.MARGIN
            + ", \"gap\": " + CapsulePlate.GAP + ", \"font\": " + str(CapsulePlate.FONT) + ", \"title_px\": "
            + CapsulePlate.TITLE_PX + ", \"title_max_lines\": " + CapsulePlate.MAX_TITLE_LINES + ", \"label_px\": "
            + CapsulePlate.LABEL_PX + ", \"min_text_px\": " + CapsulePlate.MIN_TEXT_PX + ", \"background\": "
            + str(CapsulePlate.BACKGROUND_HEX) + ", \"colorbar\": {\"thickness\": " + CapsulePlate.BAR_THICKNESS
            + ", \"ticks\": " + CapsulePlate.TICKS + ", \"label_format\": " + str(CapsulePlate.TICK_FORMAT)
            + ", \"table\": " + str(colormap) + "}}";
    }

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
        sd.getInputParts().setQuery(null);
        sd.getInputParts().setObjects((NamedObject) target);
    }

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

    private void setCamera(Scene sc, String sceneName, Camera c) {
        if (!cameraScaleResolved) {
            requireUnitD();
        }
        double[] focal = scaled(c.focal, cameraScale);
        double[] position = scaled(c.position, cameraScale);
        double[] viewUp = c.viewUp;
        double scale = c.scale * cameraScale;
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
        ParallelScale ps = (ParallelScale) sc.getCurrentView().getParallelScale();
        if (ps == null) {
            throw new RuntimeException("output_exporter: '" + sceneName + "' has no parallel scale.");
        }
        if (!near(new double[] { ps.getValue() }, new double[] { scale })) {
            ps.setValue(scale);
        }
    }

    // After setProjectionMode(PARALLEL) the getter returns Integer 1.
    private static boolean isParallel(Object mode) {
        return Integer.valueOf(1).equals(mode) || VisProjectionMode.PARALLEL.equals(mode)
            || (mode != null && "PARALLEL".equalsIgnoreCase(mode.toString()));
    }

    private static double[] vec3(Object o) {
        Object v = vector(o, 3);
        return v instanceof double[] ? (double[]) v : null;
    }

    private static boolean nearTol(double[] a, double[] b, double tol) {
        if (a == null || a.length != b.length) {
            return false;
        }
        for (int i = 0; i < a.length; i++) {
            if (Math.abs(a[i] - b[i]) > tol * Math.max(1.0, Math.abs(b[i]))) {
                return false;
            }
        }
        return true;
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

    private Object projectionRead(Object o, String where) {
        if (o instanceof Number) {
            return Long.valueOf(((Number) o).longValue());
        }
        if (o == null) {
            return new Unexpected(null);
        }
        return String.valueOf(o).toLowerCase(Locale.ROOT);
    }

    private String colorbarJson(ScalarDisplayer sd, String dispName) {
        Object range = vector(sd.getScalarDisplayQuantity().getRange(), 2);
        Legend legend = sd.getLegend();
        Object levels = integerOrUnexpected(legend.getLevels());
        Object labels = integerOrUnexpected(legend.getNumberOfLabels());
        Object format = legend.getLabelFormat();
        if (format != null && !(format instanceof String)) {
            format = new Unexpected(format);
        }
        Object clip = sd.getScalarDisplayQuantity().getClip();
        Object fill = sd.getFillMode();
        String clipText = ClipMode.NONE.equals(clip) ? "CLIP_NONE" : String.valueOf(clip);
        String fillText = ScalarFillMode.NODE_FILLED.equals(fill) ? "smooth_filled" : String.valueOf(fill);
        return "{" + slot("range", range, dispName) + ", " + slot("levels", levels, dispName)
            + ", \"clip\": " + str(clipText) + ", " + slot("labels", labels, dispName)
            + ", " + slot("label_format", format, dispName) + ", \"contour_style\": " + str(fillText)
            + ", " + slot("colormap", colormapRead(legend), dispName) + "}";
    }

    private static Object colormapRead(Legend legend) {
        Object t = legend.getLookupTable();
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

    private void exportSummaryReportHtml(File html) {
        new SimulationSummaryReporter().report(sim, html.getAbsolutePath());
    }

    // Port of TrimReportForAI (SPEC 0.20, 4.1): same output on the same HTML except the redaction.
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
        List<String> collapsed = new ArrayList<String>();
        StringBuilder props = new StringBuilder();
        for (int i = 0; i < names.size(); i++) {
            if (!KEEP_SECTIONS.contains(names.get(i))) {
                continue;
            }
            props.append("\n--- ").append(names.get(i)).append(" ---\n");
            props.append(collapseTables(parseTreeTable(lines, ranges.get(i)[0], ranges.get(i)[1]),
                                        collapsed));
        }
        sb.append(trimBlock(omitted, collapsed));
        log("setup.txt omitted sections=" + omitted.size() + " " + omitted);
        log("setup.txt collapsed tables=" + collapsed.size() + " " + collapsed);

        sb.append("\n============================================================\n");
        sb.append("SIMULATION PROPERTIES\n");
        sb.append("============================================================\n");
        sb.append(props);

        if (solutionLine > 0) {
            sb.append("\n============================================================\n");
            sb.append("SOLUTION\n");
            sb.append("============================================================\n");
            sb.append(parseSimpleTable(lines, solutionLine, lines.size()));
        }
        return sb.toString();
    }

    // The top-level sections left out, in report order ("[]" when none), and the nodes collapsed by collapseTables.
    private String trimBlock(List<String> omitted, List<String> collapsed) {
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
        if (!collapsed.isEmpty()) {
            sb.append("  Collapsed Nodes: [");
            for (int i = 0; i < collapsed.size(); i++) {
                if (i > 0) {
                    sb.append(", ");
                }
                sb.append(collapsed.get(i));
            }
            sb.append("]\n");
        }
        return sb.toString();
    }

    // Input tables: a node with at least TABLE_MIN_ROWS children, TABLE_MIN_CHARS characters and one field
    // present in TABLE_MIN_SHARE of the children keeps its line and properties; its rows become their count,
    // their fields and the sha256 of the rows as this trim would have written them (UTF-8, newline ended).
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

    // Property lines have an indent of two at any depth.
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
        List<String> out = new ArrayList<String>();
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
            List<Integer> rows = new ArrayList<Integer>();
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
            Map<String, Integer> fieldRows = new LinkedHashMap<String, Integer>();
            for (int r = 0; r < rows.size(); r++) {
                int a = rows.get(r);
                int b = (r + 1 < rows.size()) ? rows.get(r + 1) : e;
                Set<String> seen = new LinkedHashSet<String>();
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
        List<Integer> cols = new ArrayList<Integer>();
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
                Matcher nm = namePat.matcher(ln);
                if (nm.find()) {
                    nodeName = nm.group(1).trim();
                }
                depth = (nodeName != null) ? nodeDepth(ttm.group(1), cols) : computeDepth(ttm.group(1));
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

    // Depth from the connector column: counting "|" alone loses a level under a last-child ancestor.
    private static int nodeDepth(String ttContent, List<Integer> cols) {
        String s = ttContent.replace("&nbsp;", " ");
        int c = s.indexOf("+-");
        int c2 = s.indexOf("`-");
        if (c < 0 || (c2 >= 0 && c2 < c)) {
            c = c2;
        }
        if (c < 0) {
            return computeDepth(ttContent);
        }
        while (!cols.isEmpty() && cols.get(cols.size() - 1).intValue() >= c) {
            cols.remove(cols.size() - 1);
        }
        cols.add(Integer.valueOf(c));
        return cols.size();
    }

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

    // Not in TrimReportForAI: paths, host names, IPv4 addresses, port@host and e-mail addresses are redacted.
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

    private void checkStaleness(File setup) {
        if (caseSummary != null) {
            checkStalenessCase(setup);
            return;
        }
        List<String> s = readLines(setup);
        String json = readText(new File(pointDir, SUMMARY_NAME));

        SetupIterations iterationsRead = setupIterations(s);
        Long setupIterations = iterationsRead.value;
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
          .append(", \"setup_txt_source\": ").append(str(iterationsRead.source))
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
        log(rel(out) + " iterations [" + iterationsRead.source + "] " + setupIterations + "/" + jsonIterations + "/" + simIterations
            + " cd " + setupCd + "/" + num(jsonCd) + " cells " + setupCells + "/" + jsonCells + "/"
            + (simCellsWhole ? Long.toString(simCells) : "null"));

        if (!cellsOk || !iterationsOk) {
            String detail = "cells setup_txt=" + setupCells + " summary_json=" + jsonCells
                + " sim_report=" + (simCellsWhole ? Long.toString(simCells) : num(simCellsD))
                + ", iterations setup_txt=" + setupIterations + " (" + iterationsRead.source + ") summary_json=" + jsonIterations
                + " sim_report=" + simIterations;
            log("staleness: FAIL " + detail);
            throw new RuntimeException("output_exporter: staleness check failed, " + detail + ".");
        }
        log("staleness: cells and iterations ok");
    }

    private void checkStalenessCase(File setup) {
        List<String> s = readLines(setup);
        SetupIterations iterationsRead = setupIterations(s);
        Long setupIterations = iterationsRead.value;
        Long setupCells = setupCells(s);
        long simIterations = sim.getSimulationIterator().getCurrentIteration();
        StringBuilder sb = new StringBuilder();
        sb.append("{\n");
        sb.append("  \"iterations\": {\"setup_txt\": ").append(setupIterations == null ? "null" : setupIterations.toString())
          .append(", \"setup_txt_source\": ").append(str(iterationsRead.source))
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
        log(rel(out) + " iterations [" + iterationsRead.source + "] " + setupIterations + "/" + simIterations + " cells " + setupCells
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
            if ("precision".equals(ENVIRONMENT_KEYS[k])) {
                // precision comes from SystemInformation.isDoublePrecision(), not from the ending of BuildEnv.
                log("environment: BuildEnv on the Version: line = " + v);
                v = sim.getSystemInformation().isDoublePrecision() ? "double" : "mixed";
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

    // An unsteady run's setup.txt has no "Iterations:"; Continuum Iteration is read instead.
    private static final class SetupIterations {
        final Long value;
        final String source;

        SetupIterations(Long value, String source) {
            this.value = value;
            this.source = source;
        }
    }

    private static SetupIterations setupIterations(List<String> s) {
        int start = indexOfLine(s, "SOLUTION", 0);
        Long solution = null;
        boolean solutionLine = false;
        if (start >= 0) {
            for (int i = start + 1; i < s.size(); i++) {
                String t = s.get(i).trim();
                if (t.startsWith("Iterations:")) {
                    solutionLine = true;
                    solution = parseLongOrNull(firstToken(t.substring("Iterations:".length())));
                    break;
                }
            }
        }
        Set<Long> continuum = new java.util.TreeSet<Long>();
        int continuumLines = 0;
        int end = start < 0 ? s.size() : start;
        for (int i = 0; i < end; i++) {
            String t = s.get(i).trim();
            if (t.startsWith("Continuum Iteration:")) {
                continuumLines++;
                Long v = parseLongOrNull(firstToken(t.substring("Continuum Iteration:".length())));
                if (v == null) {
                    return new SetupIterations(null, "unreadable Continuum Iteration line: " + t);
                }
                continuum.add(v);
            }
        }
        if (continuum.size() > 1) {
            return new SetupIterations(null, continuumLines + " Continuum Iteration lines with values " + continuum);
        }
        Long cont = continuum.isEmpty() ? null : continuum.iterator().next();
        if (solutionLine && solution == null) {
            return new SetupIterations(null, "unreadable SOLUTION Iterations line");
        }
        if (solution != null && cont != null) {
            return solution.longValue() == cont.longValue()
                ? new SetupIterations(solution, "SOLUTION Iterations = Continuum Iteration")
                : new SetupIterations(null, "SOLUTION Iterations " + solution + " != Continuum Iteration " + cont);
        }
        if (solution != null) {
            return new SetupIterations(solution, "SOLUTION Iterations (no Continuum Iteration line)");
        }
        if (cont != null) {
            return new SetupIterations(cont, "Continuum Iteration (SOLUTION has no Iterations line: unsteady)");
        }
        return new SetupIterations(null, start < 0 ? "no SOLUTION block and no Continuum Iteration line"
            : "neither SOLUTION Iterations nor Continuum Iteration");
    }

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

    private void log(String s) {
        sim.println("output_exporter: " + s);
        if (runLog != null) {
            appendLine(runLog, LOG_PREFIX + s);
        }
    }

    private void fail(RuntimeException e) {
        String reason = scrub(String.valueOf(e.getMessage())).replace('\n', ' ').replace('\r', ' ');
        sim.println("output_exporter: FAIL " + reason);
        if (runLog != null) {
            try {
                appendLine(runLog, LOG_PREFIX + "FAIL " + reason);
            } catch (RuntimeException ignored) {
            }
        }
    }

    private String scrub(String s) {
        if (sessionBase == null || s == null) {
            return s;
        }
        String abs = sessionBase.getAbsolutePath();
        return abs.length() == 0 ? s : s.replace(abs, ".");
    }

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
                }
            }
        }
        return out;
    }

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
                }
            }
        }
    }
}
