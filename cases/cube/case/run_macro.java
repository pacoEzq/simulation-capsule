// run_macro.java -- Simcenter STAR-CCM+ 2606 case macro: modes prepare, run (steady) and unsteady.
// Reads LLM_point.properties (session directory, else the .sim directory) and the template .sim.
// prepare: mesh settings, the closed list of LLM_ objects, domain check, remesh, save.
// run / unsteady: solve the point; write summary.json, run_log.txt, monitor history and plane
// tables under work/<point>/, then save the .sim under its own name.
// SPEC 0.20: 4.2, 4.2.1.

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Properties;
import java.util.Set;

import star.base.neo.NeoObjectVector;
import star.base.report.AnalysisReport;
import star.base.report.ElementCountReport;
import star.base.report.MaxReport;
import star.base.report.MinReport;
import star.base.report.Report;
import star.base.report.ScalarReport;
import star.common.Boundary;
import star.common.FieldFunction;
import star.common.FieldFunctionTypeOption;
import star.common.PartGroup;
import star.common.Region;
import star.common.ScalarGlobalParameter;
import star.common.Simulation;
import star.common.SimulationSummaryReporter;
import star.common.SimulationIterator;
import star.common.StarMacro;
import star.common.XyzInternalTable;
import star.common.ScalarPhysicalQuantity;
import star.meshing.AutoMeshOperation;
import star.meshing.BaseSize;
import star.meshing.CustomMeshControlManager;
import star.meshing.CustomMeshControlValueManager;
import star.meshing.MeshOperationManager;
import star.meshing.PartsMinimumSurfaceSize;
import star.meshing.PartsMinimumSurfaceSizeOption;
import star.meshing.PartsRelativeOrAbsoluteSize;
import star.meshing.PartsTargetSurfaceSize;
import star.meshing.PartsTargetSurfaceSizeOption;
import star.meshing.RelativeOrAbsoluteOption;
import star.meshing.SurfaceCustomMeshControl;
import star.meshing.VolumeControlSize;
import star.meshing.VolumeCustomMeshControl;
import star.prismmesher.CustomPrismValuesManager;
import star.prismmesher.NumPrismLayers;
import star.prismmesher.PartsCustomPrismsOption;
import star.prismmesher.PartsCustomizePrismMesh;
import star.prismmesher.PrismLayerStretching;
import star.vis.PartDisplayer;
import star.vis.PointPart;
import star.vis.ScalarDisplayer;
import star.vis.ScalarFillMode;
import star.vis.Scene;
import star.vis.SimpleAnnotation;
import java.awt.Color;
import star.base.neo.DoubleVector;
import star.base.neo.NamedObject;
import star.common.AbortFileStoppingCriterion;
import star.common.SolverStoppingCriterion;
import star.common.StepStoppingCriterion;
import star.vis.Annotation;
import star.vis.AnnotationProp;
import star.vis.AnnotationPropManager;
import star.vis.ClipMode;
import star.vis.DisplayerBase;
import star.vis.Legend;
import star.vis.PartColorMode;
import star.vis.LookupTableManager;
import star.vis.PredefinedLookupTable;
import star.vis.SimpleAnnotationProp;
import star.base.report.ReportMonitor;
import star.common.Table;
import star.common.UserFieldFunction;
import star.vis.AutoRangeMode;
import star.vis.VisProjectionMode;
import star.base.report.FieldMeanMonitor;
import star.base.report.VolumeAverageReport;
import star.common.ImplicitUnsteadyModel;
import star.common.ImplicitUnsteadySolver;
import star.common.InnerIterationStoppingCriterion;
import star.common.MonitorIterationStoppingCriterion;
import star.common.MonitorIterationStoppingCriterionMinLimitType;
import star.common.MonitorIterationStoppingCriterionOption;
import star.common.PhysicalTimeStoppingCriterion;
import star.common.PhysicsContinuum;
import star.common.ResidualMonitor;
import star.common.SolverStoppingCriterionLogicalOption;
import star.common.SteadyModel;
import star.common.TimeDiscretizationOption;
import star.flow.CourantNumberFunction;
import star.flow.LaminarModel;
import star.vis.LinePart;

public class run_macro extends StarMacro {

    private static final int SAMPLING_INTERVAL = 10;
    private static final int WINDOW_ITERATIONS = 2000;
    private static final int DISCARD_ITERATIONS = 1000;
    private static final int MAX_WINDOWS = 7;
    private static final int MAX_ITERATIONS = DISCARD_ITERATIONS + MAX_WINDOWS * WINDOW_ITERATIONS;
    private static final double K_GATE = 2.0;
    private static final double K_SD = 3.0;
    private static final int MIN_CYCLES = 10;
    private static final double HYSTERESIS_SD = 0.1;
    private static final double CONVERGED_SD = 1.0e-4;
    private static final String[] QUANTITIES = { "cd", "cl", "cy", "cp_base" };
    private static final int PRISM_LAYERS_NONWALL = 0;
    private static final String CUBE_SURFACE_CONTROL = "cube_refinement";
    private static final double CUBE_SURFACE_OVER_BASE = 0.0625;
    // Wake size relative to Base Size keeps it on the same trimmer step (Base Size / 2^n) for every base.
    private static final String WAKE_CONTROL = "wake_refinement";
    private static final double WAKE_OVER_BASE = 0.125;
    private static final int PRISM_LAYERS_DEFAULT = 12;
    private static final double PRISM_STRETCHING_DEFAULT = 1.2;
    private static final String[] LEFTOVER_SCENES = {
        "scene_y0", "scene_x1", "scene_x2", "scene_x4", "Geometry Scene 1", "Mesh Scene 1", "Scalar Scene 1"
    };
    private static final String[] LEFTOVER_ANNOTATIONS = { "anno_y0", "anno_x1", "anno_x2", "anno_x4" };
    private static final String[] LEFTOVER_TABLES = { "table_y0", "table_x1", "table_x2", "table_x4" };
    private static final String PLANE_SCENE = "LLM_plane_u_over_U";
    private static final String PLANE_DISP = "LLM_disp_plane_u_over_U";
    private static final String PLANE_BODY = "LLM_body_plane_u_over_U";
    private static final String PLANE_TITLE = "LLM_title_plane_u_over_U";
    private static final String PLANE_FIELD = "u_over_U";
    private static final int OWNED_OBJECTS_EXPECTED = 28;
    private static final String PRISM_CONTROL = "LLM_prism_off_nonwall";
    private static final String PROBE = "LLM_probe_axis_x2D";
    private static final String[] OWNED_FIXED_REPORTS = { "LLM_u_over_U_axis_x2D", "LLM_cell_count" };
    private static final String LLM_PREFIX = "LLM_";
    private static final String[] DOMAIN_AXES = { "x", "y", "z" };
    private static final String TMP_PREFIX = "LLM_tmp_";
    private static final double DOMAIN_TOLERANCE_D = 1e-3;
    private static final double BASE_SIZE_OVER_D_DEFAULT = 0.5;
    private static final double RANGE_PLANE_MIN = -0.8;
    private static final double RANGE_PLANE_MAX = 1.4;
    private static final int COLOR_BAR_LEVELS = 256;
    private static final String COLOR_BAR_COLORMAP = "blue-red uniform perception";
    private static final int COLOR_BAR_LABELS = 6;
    private static final String COLOR_BAR_LABEL_FORMAT = "%.2f";
    private static final double[] TITLE_POSITION = { 0.023, 0.916, 0.0 };
    private static final double MASS_IMBALANCE_LIMIT = 1.0e-3;
    // The first samples after the Re jump are transient; NaN/Inf checks get no grace.
    private static final int MASS_IMBALANCE_GRACE_ITERATIONS = 100;
    private static final String MU_EXPRESSION = "${rho}*${U}*${D}/${Re}";
    private static final String PROPS_NAME = "LLM_point.properties";
    private static final String WORK_DIR = "work";

    private static final String[] WALL_BOUNDARIES = {
        "cube_back", "cube_bottom", "cube_front", "cube_left", "cube_right", "cube_top"
    };
    private static final String[] NONWALL_BOUNDARIES = {
        "inlet", "outlet", "lateral_yminus", "lateral_yplus", "lateral_zminus", "lateral_zplus"
    };
    private static final String[] INHERITED_PARAMETERS = { "D", "U", "rho", "Re", "mu" };
    private static final String[] INHERITED_FIELD_FUNCTIONS = {
        "cp", "u_over_U", "v_over_U", "w_over_U", "x_D", "y_D", "z_D"
    };
    private static final String[] RENAMED_FIELD_FUNCTIONS_OLD = { "u_U", "v_U", "w_U" };
    private static final String[] RENAMED_FIELD_FUNCTIONS_NEW = { "u_over_U", "v_over_U", "w_over_U" };
    private static final String[] INHERITED_PARTS = {
        "grid_x1", "grid_x2", "grid_x4", "grid_y0",
        "section_x1", "section_x2", "section_x4", "section_y0", "wake_reversed"
    };
    private static final String[] INHERITED_REPORTS = {
        "cd", "cd_friction", "cd_pressure", "cl", "cy",
        "cp_base", "cp_min", "cp_stagnation",
        "mass_imbalance", "mdot_in", "mdot_out",
        "recirculation_length_D", "x_reattach"
    };
    private static final String[] INHERITED_MONITORS = { "cd_monitor", "cl_monitor" };
    private static final String[] INHERITED_CRITERIA = { "cd_asymptotic", "cl_asymptotic", "Maximum Steps" };

    private static final String[] FIELDS = { "cp", "u_over_U" };
    private static final String[] EXTREMA = { "min", "max" };
    private static final String[] PLANES = { "y0", "x1", "x2", "x4" };

    private static String fieldFunctionNameOf(String field) {
        if ("cp".equals(field)) {
            return "cp";
        }
        if ("u_over_U".equals(field)) {
            return "u_over_U";
        }
        throw new RuntimeException("run_macro: unknown field label '" + field + "'.");
    }

    private static final String[] MEAN_EXTRA_QUANTITIES = {
        "x_reattach", "recirculation_length_D", "LLM_u_over_U_axis_x2D"
    };
    private static final String[] COMPONENT_EXTRA_QUANTITIES = {
        "cd_pressure", "cd_friction", "mdot_in", "mdot_out"
    };
    private static final String[] MIN_EXTRA_QUANTITIES = { "cp_min" };
    private static final String[] MAX_EXTRA_QUANTITIES = { "cp_stagnation" };

    private static String planeExtremeReportName(String field, String plane, String extremum) {
        return "LLM_" + field + "_" + extremum + "_" + plane;
    }

    private static String[] planeExtremeReportNames(String extremum) {
        String[] names = new String[PLANES.length * FIELDS.length];
        int i = 0;
        for (int p = 0; p < PLANES.length; p++) {
            for (int f = 0; f < FIELDS.length; f++) {
                names[i++] = planeExtremeReportName(FIELDS[f], PLANES[p], extremum);
            }
        }
        return names;
    }

    private Simulation sim;
    private final List<String> logLines = new ArrayList<String>();
    private final List<String> createdObjects = new ArrayList<String>();
    private final List<String> foundObjects = new ArrayList<String>();
    private final List<String> modifiedObjects = new ArrayList<String>();
    private final List<String> preconditionsChecked = new ArrayList<String>();
    private final List<String> unresolvedNotes = new ArrayList<String>();

    public void execute() {
        sim = getActiveSimulation();

        String[] propsLocation = new String[1];
        Properties props = loadProperties(propsLocation);
        String mode = requireProperty(props, "mode");
        if (!"prepare".equals(mode) && !"run".equals(mode)) {
            throw new RuntimeException("run_macro: property 'mode' must be 'prepare' or 'run', got '" + mode + "'.");
        }

        log("mode=" + mode);
        log("properties_file_directory=" + propsLocation[0]);

        if ("prepare".equals(mode)) {
            doPrepare(props);
        } else {
            doRun(props);
        }
    }

    private Properties loadProperties(String[] whichDirOut) {
        String sessionDir = null;
        try {
            sessionDir = sim.getSessionDir();
        } catch (Exception e) {
            sessionDir = null;
        }
        File candidate = null;
        String which = null;
        if (sessionDir != null && sessionDir.length() > 0) {
            File f = new File(sessionDir, PROPS_NAME);
            if (f.isFile()) {
                candidate = f;
                which = "session directory (Simulation.getSessionDir)";
            }
        }
        if (candidate == null) {
            File simDir = null;
            try {
                File sf = sim.getSessionDirFile();
                simDir = sf;
            } catch (Exception e) {
                simDir = null;
            }
            if (simDir != null) {
                File f = new File(simDir, PROPS_NAME);
                if (f.isFile()) {
                    candidate = f;
                    which = "directory of the .sim file (Simulation.getSessionDirFile)";
                }
            }
        }
        if (candidate == null) {
            throw new RuntimeException("run_macro: could not locate '" + PROPS_NAME
                + "' in the session directory nor in the directory of the .sim file.");
        }
        whichDirOut[0] = which;

        Properties p = new Properties();
        FileInputStream in = null;
        try {
            in = new FileInputStream(candidate);
            p.load(in);
        } catch (Exception e) {
            throw new RuntimeException("run_macro: could not parse '" + PROPS_NAME + "': " + e.getMessage());
        } finally {
            if (in != null) {
                try {
                    in.close();
                } catch (Exception ignored) {
                }
            }
        }
        return p;
    }

    private String requireProperty(Properties p, String key) {
        String v = p.getProperty(key);
        if (v == null) {
            throw new RuntimeException("run_macro: property '" + key + "' missing from " + PROPS_NAME + ".");
        }
        v = v.trim();
        if (v.length() == 0) {
            throw new RuntimeException("run_macro: property '" + key + "' is empty in " + PROPS_NAME + ".");
        }
        return v;
    }

    private int requireIntProperty(Properties p, String key) {
        String v = requireProperty(p, key);
        try {
            return Integer.parseInt(v);
        } catch (NumberFormatException e) {
            throw new RuntimeException("run_macro: property '" + key + "' is not an integer: '" + v + "'.");
        }
    }

    private ScalarGlobalParameter parameter(String name) {
        Object o = sim.getGlobalParameterManager().hasObject(name);
        if (o == null) {
            sim.println("run_macro: missing global parameter: " + name);
            throw new RuntimeException("run_macro: missing global parameter '" + name + "'.");
        }
        if (!(o instanceof ScalarGlobalParameter)) {
            sim.println("run_macro: wrong type for global parameter: " + name);
            throw new RuntimeException("run_macro: global parameter '" + name + "' is not a ScalarGlobalParameter.");
        }
        return (ScalarGlobalParameter) o;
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
            sim.println("run_macro: missing region: " + name);
            throw new RuntimeException("run_macro: missing region '" + name + "'.");
        }
        if (!(o instanceof Region)) {
            throw new RuntimeException("run_macro: object '" + name + "' is not a Region.");
        }
        return (Region) o;
    }

    // BoundaryManager.getObject may throw or return null on a missing name; both count as absent.
    private Boundary boundary(Region r, String name) {
        Object o;
        try {
            o = r.getBoundaryManager().getObject(name);
        } catch (RuntimeException e) {
            o = null;
        }
        if (o == null) {
            sim.println("run_macro: missing boundary: " + name);
            throw new RuntimeException("run_macro: missing boundary '" + name + "'.");
        }
        if (!(o instanceof Boundary)) {
            throw new RuntimeException("run_macro: object '" + name + "' is not a Boundary.");
        }
        return (Boundary) o;
    }

    private FieldFunction fieldFunction(String name) {
        Object o = sim.getFieldFunctionManager().hasObject(name);
        if (isMissingFieldFunction(o)) {
            String msg = "run_macro: error: missing field function '" + name + "'.";
            sim.println(msg);
            throw new RuntimeException(msg);
        }
        if (!(o instanceof FieldFunction)) {
            throw new RuntimeException("run_macro: object '" + name + "' is not a FieldFunction.");
        }
        return (FieldFunction) o;
    }

    // getFunction returns a NullFieldFunction, not null, for a name that does not exist.
    private static boolean isMissingFieldFunction(Object ff) {
        return ff == null || ff.getClass().getSimpleName().equals("NullFieldFunction");
    }

    private UserFieldFunction userFieldFunctionOrNull(String name) {
        Object o = sim.getFieldFunctionManager().getFunction(name);
        if (isMissingFieldFunction(o)) {
            return null;
        }
        if (!(o instanceof UserFieldFunction)) {
            throw new RuntimeException("run_macro: field function '" + name + "' is a "
                + o.getClass().getSimpleName() + ", not a UserFieldFunction; it cannot be renamed.");
        }
        return (UserFieldFunction) o;
    }

    private void renameVelocityRatioFunctions() {
        for (int i = 0; i < RENAMED_FIELD_FUNCTIONS_NEW.length; i++) {
            String oldName = RENAMED_FIELD_FUNCTIONS_OLD[i];
            String newName = RENAMED_FIELD_FUNCTIONS_NEW[i];
            UserFieldFunction byNew = userFieldFunctionOrNull(newName);
            UserFieldFunction byOld = userFieldFunctionOrNull(oldName);
            if (byNew != null && byOld != null && byNew != byOld) {
                throw new RuntimeException("run_macro: field functions '" + oldName + "' and '" + newName
                    + "' are both present; remove one by hand before prepare renames it.");
            }
            UserFieldFunction ff = byNew != null ? byNew : byOld;
            if (ff == null) {
                String msg = "run_macro: error: field function '" + newName + "' missing, and '" + oldName
                    + "' too; nothing to rename.";
                sim.println(msg);
                throw new RuntimeException(msg);
            }
            if (byNew == null) {
                ff.setFunctionName(newName);
                modified(oldName, "Function Name", oldName, newName);
            } else {
                found(newName + " function name already " + newName);
            }
            String oldPresentation = ff.getPresentationName();
            if (!newName.equals(oldPresentation)) {
                ff.setPresentationName(newName);
                modified(oldPresentation, "Presentation Name", oldPresentation, newName);
            } else {
                found(newName + " presentation name already " + newName);
            }
            if (userFieldFunctionOrNull(newName) == null) {
                throw new RuntimeException("run_macro: field function '" + newName
                    + "' not found by its name after the rename.");
            }
        }
    }

    private void requireRenamedFieldFunctions() {
        for (int i = 0; i < RENAMED_FIELD_FUNCTIONS_NEW.length; i++) {
            String newName = RENAMED_FIELD_FUNCTIONS_NEW[i];
            if (!isMissingFieldFunction(sim.getFieldFunctionManager().hasObject(newName))) {
                continue;
            }
            String oldName = RENAMED_FIELD_FUNCTIONS_OLD[i];
            boolean oldThere = !isMissingFieldFunction(sim.getFieldFunctionManager().hasObject(oldName));
            String msg = "run_macro: error: field function '" + newName + "' not found"
                + (oldThere ? "; the .sim still carries '" + oldName + "', run mode=prepare to rename it" : "")
                + ".";
            sim.println(msg);
            throw new RuntimeException(msg);
        }
    }

    // getPart throws on a missing name; hasObject is the existence test.
    private Object derivedPart(String name) {
        Object p = sim.getPartManager().hasObject(name);
        if (p == null) {
            sim.println("run_macro: missing derived part: " + name);
            throw new RuntimeException("run_macro: missing derived part '" + name + "'.");
        }
        return p;
    }

    private Report report(String name) {
        Report r = sim.getReportManager().getReport(name);
        if (r == null) {
            sim.println("run_macro: missing report: " + name);
            throw new RuntimeException("run_macro: missing report '" + name + "'.");
        }
        return r;
    }

    private boolean reportExists(String name) {
        return sim.getReportManager().hasObject(name) != null;
    }

    // MeshOperationManager.getObject may throw or return null on a missing name; both count as absent.
    private AutoMeshOperation meshCube() {
        MeshOperationManager mom = sim.get(MeshOperationManager.class);
        Object op;
        try {
            op = mom.getObject("mesh_cube");
        } catch (RuntimeException e) {
            op = null;
        }
        if (op == null) {
            sim.println("run_macro: missing mesh operation: mesh_cube");
            throw new RuntimeException("run_macro: missing mesh operation 'mesh_cube'.");
        }
        if (!(op instanceof AutoMeshOperation)) {
            throw new RuntimeException("run_macro: mesh operation 'mesh_cube' is not an AutoMeshOperation.");
        }
        return (AutoMeshOperation) op;
    }

    // Report.monitoredValue() returns SI regardless of getUnits().
    private double value(String reportName) {
        return report(reportName).monitoredValue();
    }

    // MonitorManager.getObject throws on a missing name; hasObject is the existence test.
    private ReportMonitor monitor(String name) {
        Object o = sim.getMonitorManager().hasObject(name);
        if (o == null) {
            sim.println("run_macro: missing monitor: " + name);
            throw new RuntimeException("run_macro: missing monitor '" + name + "'.");
        }
        if (!(o instanceof ReportMonitor)) {
            throw new RuntimeException("run_macro: object '" + name + "' is not a ReportMonitor.");
        }
        return (ReportMonitor) o;
    }

    private void doPrepare(Properties props) {
        double baseSizeOverD = optionalPositiveDouble(props, "base_size_over_D", BASE_SIZE_OVER_D_DEFAULT);
        double baseSize = baseSizeOverD * parameter("D").getQuantity().getSIValue();
        log("base_size_over_D=" + baseSizeOverD + " base_size_m=" + baseSize + " cube_surface_size="
            + CUBE_SURFACE_OVER_BASE * baseSizeOverD + "*${D} wake_size=" + WAKE_OVER_BASE * baseSizeOverD + "*${D}");

        renameVelocityRatioFunctions();
        checkInheritedObjects();

        Region fluid = region("fluid");
        AutoMeshOperation mesh = meshCube();

        BaseSize bs = mesh.getDefaultValues().get(BaseSize.class);
        double oldBase = bs.getSIValue();
        if (oldBase != baseSize) {
            bs.setValue(baseSize);
            modified("mesh_cube", "Base Size", String.valueOf(oldBase), String.valueOf(baseSize));
        } else {
            found("mesh_cube Base Size already " + baseSize);
        }

        applyCubeSurfaceSizes(Double.toString(CUBE_SURFACE_OVER_BASE * baseSizeOverD) + "*${D}");
        applyWakeSize(Double.toString(WAKE_OVER_BASE * baseSizeOverD) + "*${D}");
        applyDefaultPrismLayers(mesh);

        provisionPrismOffControl(mesh, fluid);

        PointPart probe = provisionProbe(fluid);

        provisionScalarReport("LLM_u_over_U_axis_x2D", true, fieldFunction("u_over_U"), probe);

        provisionElementCountReport("LLM_cell_count", fluid);

        for (int f = 0; f < FIELDS.length; f++) {
            for (int e = 0; e < EXTREMA.length; e++) {
                for (int p = 0; p < PLANES.length; p++) {
                    String name = "LLM_" + FIELDS[f] + "_" + EXTREMA[e] + "_" + PLANES[p];
                    boolean isMax = "max".equals(EXTREMA[e]);
                    FieldFunction ff = fieldFunction(fieldFunctionNameOf(FIELDS[f]));
                    Object section = derivedPart("section_" + PLANES[p]);
                    provisionScalarReport(name, isMax, ff, section);
                }
            }
        }

        for (int p = 0; p < PLANES.length; p++) {
            provisionTable("LLM_table_" + PLANES[p], "grid_" + PLANES[p]);
        }

        provisionPlaneScene(fluid);

        try {
            removeT3Leftovers();
            removeUnlistedLlmObjects();
            fixPlaneCamera();
            fixColorbarRanges();
            checkOwnedObjects();
            log("prepare: closed list of " + OWNED_OBJECTS_EXPECTED + " present");
        } catch (RuntimeException e) {
            log("prepare: FAIL " + e.getMessage());
            throw e;
        }

        log("executing mesh pipeline (MeshOperationManager.executeAll)");
        sim.get(MeshOperationManager.class).executeAll();
        sim.clearSolution();
        log("solution cleared");

        double cells = value("LLM_cell_count");
        log("mesh_cells=" + cells);
        probeGeometry(props, fluid);

        sim.saveState(sim.getSessionPath());
        log("simulation saved in place");

        writeRunLog(prepareRunLogBody(baseSizeOverD, baseSize, cells), sessionRelativeDir(WORK_DIR + File.separator + "_prepare"));
    }

    private void applyCubeSurfaceSizes(String cubeSurfaceSize) {
        String name = CUBE_SURFACE_CONTROL;
        AutoMeshOperation mesh = meshCube();
        Object existing = mesh.getCustomMeshControls().hasObject(name);
        if (existing == null) {
            throw new RuntimeException("run_macro: missing custom mesh control '" + name + "'.");
        }
        if (!(existing instanceof SurfaceCustomMeshControl)) {
            throw new RuntimeException("run_macro: '" + name + "' exists but is not a SurfaceCustomMeshControl.");
        }
        SurfaceCustomMeshControl ctrl = (SurfaceCustomMeshControl) existing;
        found(name);

        PartsTargetSurfaceSizeOption tgtOpt = ctrl.getCustomConditions().get(PartsTargetSurfaceSizeOption.class);
        if (tgtOpt.getSelectedElement() != PartsTargetSurfaceSizeOption.Type.CUSTOM) {
            String old = String.valueOf(tgtOpt.getSelectedElement());
            tgtOpt.setSelected(PartsTargetSurfaceSizeOption.Type.CUSTOM);
            modified(name, "Target Surface Size (option)", old, "CUSTOM");
        } else {
            found(name + " Target Surface Size option already CUSTOM");
        }
        PartsMinimumSurfaceSizeOption minOpt = ctrl.getCustomConditions().get(PartsMinimumSurfaceSizeOption.class);
        if (minOpt.getSelectedElement() != PartsMinimumSurfaceSizeOption.Type.CUSTOM) {
            String old = String.valueOf(minOpt.getSelectedElement());
            minOpt.setSelected(PartsMinimumSurfaceSizeOption.Type.CUSTOM);
            modified(name, "Minimum Surface Size (option)", old, "CUSTOM");
        } else {
            found(name + " Minimum Surface Size option already CUSTOM");
        }

        CustomMeshControlValueManager values = ctrl.getCustomValues();
        applyAbsoluteSurfaceSize(name, "Target Surface Size",
            values.get(PartsTargetSurfaceSize.class), cubeSurfaceSize);
        applyAbsoluteSurfaceSize(name, "Minimum Surface Size",
            values.get(PartsMinimumSurfaceSize.class), cubeSurfaceSize);
    }

    private void applyAbsoluteSurfaceSize(String controlName, String label, PartsRelativeOrAbsoluteSize size,
            String cubeSurfaceSize) {
        RelativeOrAbsoluteOption opt = size.getRelativeOrAbsoluteOption();
        if (opt.getSelectedElement() != RelativeOrAbsoluteOption.Type.ABSOLUTE) {
            String old = String.valueOf(opt.getSelectedElement());
            opt.setSelected(RelativeOrAbsoluteOption.Type.ABSOLUTE);
            modified(controlName, label + " (relative/absolute)", old, "ABSOLUTE");
        } else {
            found(controlName + " " + label + " already ABSOLUTE");
        }
        ScalarPhysicalQuantity q = size.getAbsoluteSizeValue();
        String oldDef = q.getDefinition();
        if (!cubeSurfaceSize.equals(oldDef)) {
            q.setDefinition(cubeSurfaceSize);
            modified(controlName, label, String.valueOf(oldDef), cubeSurfaceSize);
        } else {
            found(controlName + " " + label + " already " + cubeSurfaceSize);
        }
    }

    private void applyWakeSize(String wakeSize) {
        Object existing = meshCube().getCustomMeshControls().hasObject(WAKE_CONTROL);
        if (!(existing instanceof VolumeCustomMeshControl)) {
            throw new RuntimeException("run_macro: custom mesh control '" + WAKE_CONTROL + "' is "
                + (existing == null ? "missing" : "a " + existing.getClass().getSimpleName())
                + ", not a VolumeCustomMeshControl.");
        }
        found(WAKE_CONTROL);
        VolumeControlSize size = ((VolumeCustomMeshControl) existing).getCustomValues().get(VolumeControlSize.class);
        Object optObj = size.getRelativeOrAbsoluteOption();
        if (!(optObj instanceof RelativeOrAbsoluteOption)) {
            throw new RuntimeException("run_macro: size option of '" + WAKE_CONTROL + "' read as "
                + (optObj == null ? "null" : optObj.getClass().getName()) + ".");
        }
        RelativeOrAbsoluteOption opt = (RelativeOrAbsoluteOption) optObj;
        if (opt.getSelectedElement() != RelativeOrAbsoluteOption.Type.ABSOLUTE) {
            String old = String.valueOf(opt.getSelectedElement());
            opt.setSelected(RelativeOrAbsoluteOption.Type.ABSOLUTE);
            modified(WAKE_CONTROL, "Custom Size (relative/absolute)", old, "ABSOLUTE");
        } else {
            found(WAKE_CONTROL + " Custom Size already ABSOLUTE");
        }
        Object qObj = size.getAbsoluteSizeValue();
        if (!(qObj instanceof ScalarPhysicalQuantity)) {
            throw new RuntimeException("run_macro: absolute size of '" + WAKE_CONTROL + "' read as "
                + (qObj == null ? "null" : qObj.getClass().getName()) + ".");
        }
        ScalarPhysicalQuantity q = (ScalarPhysicalQuantity) qObj;
        String oldDef = q.getDefinition();
        if (!wakeSize.equals(oldDef)) {
            q.setDefinition(wakeSize);
            modified(WAKE_CONTROL, "Custom Size", String.valueOf(oldDef), wakeSize);
        } else {
            found(WAKE_CONTROL + " Custom Size already " + wakeSize);
        }
    }

    private void applyDefaultPrismLayers(AutoMeshOperation mesh) {
        NumPrismLayers layers = mesh.getDefaultValues().get(NumPrismLayers.class);
        int oldLayers = layers.getNumLayersValue().getValue();
        if (oldLayers != PRISM_LAYERS_DEFAULT) {
            layers.setNumLayers(PRISM_LAYERS_DEFAULT);
            modified("mesh_cube", "Number of Prism Layers",
                String.valueOf(oldLayers), String.valueOf(PRISM_LAYERS_DEFAULT));
        } else {
            found("mesh_cube Number of Prism Layers already " + PRISM_LAYERS_DEFAULT);
        }

        PrismLayerStretching stretching = mesh.getDefaultValues().get(PrismLayerStretching.class);
        double oldStretch = stretching.getStretchingQuantity().getSIValue();
        if (oldStretch != PRISM_STRETCHING_DEFAULT) {
            stretching.setStretching(PRISM_STRETCHING_DEFAULT);
            modified("mesh_cube", "Prism Layer Stretching",
                String.valueOf(oldStretch), String.valueOf(PRISM_STRETCHING_DEFAULT));
        } else {
            found("mesh_cube Prism Layer Stretching already " + PRISM_STRETCHING_DEFAULT);
        }
    }

    private void provisionPrismOffControl(AutoMeshOperation mesh, Region fluid) {
        String name = "LLM_prism_off_nonwall";
        CustomMeshControlManager controls = mesh.getCustomMeshControls();
        Object existing = controls.hasObject(name);
        SurfaceCustomMeshControl ctrl;
        if (existing == null) {
            ctrl = controls.createSurfaceControl();
            ctrl.setPresentationName(name);
            created(name + " (SurfaceCustomMeshControl under mesh_cube)");
        } else {
            if (!(existing instanceof SurfaceCustomMeshControl)) {
                throw new RuntimeException("run_macro: '" + name + "' exists but is not a SurfaceCustomMeshControl.");
            }
            ctrl = (SurfaceCustomMeshControl) existing;
            found(name);
        }

        if (!ctrl.getEnableControl()) {
            ctrl.setEnableControl(true);
            modified(name, "Enable Control", "false", "true");
        }

        // Cleared, then set, so a re-run does not stack surfaces.
        List<star.common.PartSurface> surfaces = new ArrayList<star.common.PartSurface>();
        for (int i = 0; i < NONWALL_BOUNDARIES.length; i++) {
            Boundary b = boundary(fluid, NONWALL_BOUNDARIES[i]);
            Collection<star.common.PartSurface> ps = b.getPartSurfaceGroup().getObjects();
            if (ps == null || ps.isEmpty()) {
                throw new RuntimeException("run_macro: boundary '" + NONWALL_BOUNDARIES[i] + "' has no part surfaces.");
            }
            surfaces.addAll(ps);
        }
        ctrl.getGeometryObjects().setQuery(null);
        ctrl.getGeometryObjects().setObjects(surfaces.toArray(new star.common.PartSurface[0]));
        modified(name, "Part Surfaces", "(replaced)", surfaces.size() + " part surfaces of the six non-wall boundaries");

        PartsCustomizePrismMesh customize = ctrl.getCustomConditions().get(PartsCustomizePrismMesh.class);
        customize.getCustomPrismOptions().setSelected(PartsCustomPrismsOption.Type.DISABLE);
        modified(name, "Customize Prism Mesh", "(unread)", "DISABLE");
    }

    private PointPart provisionProbe(Region fluid) {
        String name = "LLM_probe_axis_x2D";
        Object existing = sim.getPartManager().hasObject(name);
        PointPart pp;
        if (existing == null) {
            pp = sim.getPartManager().createPointPart();
            pp.setPresentationName(name);
            created(name + " (PointPart)");
        } else {
            if (!(existing instanceof PointPart)) {
                throw new RuntimeException("run_macro: '" + name + "' exists but is not a PointPart.");
            }
            pp = (PointPart) existing;
            found(name);
        }
        List<NamedObject> input = new ArrayList<NamedObject>();
        input.add(fluid);
        pp.setInputPartsCollection(input);
        modified(name, "Input Parts", "(unread)", "fluid");
        double d = parameter("D").getQuantity().getSIValue();
        // A point probe takes the value of the cell containing the point.
        double[] point = { 2.0 * d, 0.0, 0.0 };
        pp.setPoint(new DoubleVector(point));
        modified(name, "Point", "(unread)", "[" + point[0] + ", 0.0, 0.0] from 2.0 * D with D = " + d);
        return pp;
    }

    private void provisionScalarReport(String name, boolean isMax, FieldFunction ff, Object part) {
        ScalarReport rep;
        if (!reportExists(name)) {
            if (isMax) {
                rep = sim.getReportManager().createReport(MaxReport.class);
            } else {
                rep = sim.getReportManager().createReport(MinReport.class);
            }
            rep.setPresentationName(name);
            created(name + " (" + (isMax ? "MaxReport" : "MinReport") + ")");
        } else {
            Report r = report(name);
            if (!(r instanceof ScalarReport)) {
                throw new RuntimeException("run_macro: report '" + name + "' is not a ScalarReport.");
            }
            if (isMax && !(r instanceof MaxReport)) {
                throw new RuntimeException("run_macro: report '" + name + "' exists but is not a MaxReport.");
            }
            if (!isMax && !(r instanceof MinReport)) {
                throw new RuntimeException("run_macro: report '" + name + "' exists but is not a MinReport.");
            }
            rep = (ScalarReport) r;
            found(name);
        }
        FieldFunction oldFf = rep.getFieldFunction();
        if (oldFf != ff) {
            rep.setFieldFunction(ff);
            modified(name, "Field Function", oldFf == null ? "null" : oldFf.getPresentationName(),
                ff.getPresentationName());
        }
        addPartToReport(name, rep, part);
    }

    private void provisionElementCountReport(String name, Region fluid) {
        ElementCountReport rep;
        if (!reportExists(name)) {
            rep = sim.getReportManager().createReport(ElementCountReport.class);
            rep.setPresentationName(name);
            created(name + " (ElementCountReport)");
        } else {
            Report r = report(name);
            if (!(r instanceof ElementCountReport)) {
                throw new RuntimeException("run_macro: report '" + name + "' is not an ElementCountReport.");
            }
            rep = (ElementCountReport) r;
            found(name);
        }
        addPartToReport(name, rep, fluid);
    }

    private void addPartToReport(String reportName, AnalysisReport rep, Object part) {
        PartGroup pg = rep.getParts();
        if (!(part instanceof star.base.neo.NamedObject)) {
            throw new RuntimeException("run_macro: part for report '" + reportName + "' is not a NamedObject.");
        }
        star.base.neo.NamedObject no = (star.base.neo.NamedObject) part;
        boolean alreadyIn1 = false;
        try { alreadyIn1 = (pg.getPart(no.getPresentationName()) != null); }
        catch (RuntimeException e1) { alreadyIn1 = false; }
        if (!alreadyIn1) {
            pg.addPart(no);
            modified(reportName, "Parts", "(without " + no.getPresentationName() + ")",
                "+" + no.getPresentationName());
        }
    }

    private void provisionTable(String name, String gridPartName) {
        Object existing = sim.getTableManager().hasTable(name);
        XyzInternalTable table;
        if (existing == null) {
            table = sim.getTableManager().createTabularObject(XyzInternalTable.class);
            table.setPresentationName(name);
            created(name + " (XyzInternalTable)");
        } else {
            if (!(existing instanceof XyzInternalTable)) {
                throw new RuntimeException("run_macro: table '" + name + "' exists but is not an XyzInternalTable.");
            }
            table = (XyzInternalTable) existing;
            found(name);
        }

        Object grid = derivedPart(gridPartName);
        if (!(grid instanceof star.base.neo.NamedObject)) {
            throw new RuntimeException("run_macro: derived part '" + gridPartName + "' is not a NamedObject.");
        }
        star.base.neo.NamedObject gridNo = (star.base.neo.NamedObject) grid;
        boolean alreadyIn2 = false;
        try { alreadyIn2 = (table.getParts().getPart(gridNo.getPresentationName()) != null); }
        catch (RuntimeException e2) { alreadyIn2 = false; }
        if (!alreadyIn2) {
            table.getParts().addPart(gridNo);
            modified(name, "Parts", "(without " + gridPartName + ")", "+" + gridPartName);
        }

        List<FieldFunction> ffs = new ArrayList<FieldFunction>(Arrays.<FieldFunction>asList(
            fieldFunction("x_D"), fieldFunction("y_D"), fieldFunction("z_D"),
            fieldFunction("cp"), fieldFunction("u_over_U"), fieldFunction("v_over_U"), fieldFunction("w_over_U")));
        table.setFieldFunctions(ffs);
        modified(name, "Field Functions", "(unread)", "x_D,y_D,z_D,cp,u_over_U,v_over_U,w_over_U");

        table.setRepresentation(sim.getRepresentationManager().getDefaultFvRepresentation());
        modified(name, "Representation", "(unread)", "default FV representation");

        if (!table.getExtractVertexData()) {
            table.setExtractVertexData(true);
            modified(name, "Data on Vertices", "false", "true");
        }
    }

    private void provisionPlaneScene(Region fluid) {
        Scene scene = sim.getSceneManager().hasScene(PLANE_SCENE);
        if (scene == null) {
            scene = sim.getSceneManager().createScene();
            scene.setPresentationName(PLANE_SCENE);
            created(PLANE_SCENE + " (Scene)");
        } else {
            found(PLANE_SCENE);
        }
        provisionScalarDisplayer(scene, PLANE_DISP, PLANE_FIELD);
        provisionBodyDisplayer(scene, PLANE_BODY, fluid);
        provisionTitle(PLANE_SCENE, scene, PLANE_TITLE, PLANE_FIELD + " on plane");
    }

    private ScalarDisplayer provisionScalarDisplayer(Scene scene, String dispName, String field) {
        ScalarDisplayer sd;
        if (!scene.getDisplayerManager().hasDisplayer(dispName)) {
            sd = scene.getDisplayerManager().createScalarDisplayer(dispName);
            sd.setPresentationName(dispName);
            created(dispName + " (ScalarDisplayer)");
        } else {
            Object d = scene.getDisplayerManager().getObject(dispName);
            if (!(d instanceof ScalarDisplayer)) {
                throw new RuntimeException("run_macro: displayer '" + dispName + "' is not a ScalarDisplayer.");
            }
            sd = (ScalarDisplayer) d;
            found(dispName);
        }
        sd.setRepresentation(sim.getRepresentationManager().getDefaultFvRepresentation());
        sd.setFillMode(ScalarFillMode.NODE_FILLED);
        modified(dispName, "Contour Style", "(unread)", "NODE_FILLED (Smooth Filled)");
        // Setting the function resets a manual range, so it goes first.
        sd.getScalarDisplayQuantity().setFieldFunction(fieldFunction(fieldFunctionNameOf(field)));
        modified(dispName, "Function", "(unread)", fieldFunctionNameOf(field));
        sd.getScalarDisplayQuantity().setClip(ClipMode.NONE);
        modified(dispName, "Clip", "(unread)", "NONE (clamp)");
        Legend legend = sd.getLegend();
        legend.setLevels(COLOR_BAR_LEVELS);
        modified(dispName, "Color Bar Levels", "(unread)", String.valueOf(COLOR_BAR_LEVELS));
        applyLegendDeclared(dispName, legend);
        return sd;
    }

    private void applyLegendDeclared(String dispName, Legend legend) {
        PredefinedLookupTable lut = colorBarLookupTable();
        Object oldLut = legend.getLookupTable();
        if (!lut.equals(oldLut)) {
            legend.setLookupTable(lut);
            modified(dispName, "Color Map", lookupTableName(oldLut), COLOR_BAR_COLORMAP);
        } else {
            found(dispName + " Color Map already '" + COLOR_BAR_COLORMAP + "'");
        }

        Object oldLabels = legend.getNumberOfLabels();
        if (!(oldLabels instanceof Number && ((Number) oldLabels).longValue() == COLOR_BAR_LABELS)) {
            legend.setNumberOfLabels(COLOR_BAR_LABELS);
            modified(dispName, "Number of Labels", String.valueOf(oldLabels), String.valueOf(COLOR_BAR_LABELS));
        } else {
            found(dispName + " Number of Labels already " + COLOR_BAR_LABELS);
        }

        Object oldFormat = legend.getLabelFormat();
        if (!COLOR_BAR_LABEL_FORMAT.equals(oldFormat)) {
            legend.setLabelFormat(COLOR_BAR_LABEL_FORMAT);
            modified(dispName, "Label Format", String.valueOf(oldFormat), COLOR_BAR_LABEL_FORMAT);
        } else {
            found(dispName + " Label Format already '" + COLOR_BAR_LABEL_FORMAT + "'");
        }
    }

    private PredefinedLookupTable colorBarLookupTable() {
        Object o = sim.get(LookupTableManager.class).getObject(COLOR_BAR_COLORMAP);
        if (!(o instanceof PredefinedLookupTable)) {
            throw new RuntimeException("run_macro: lookup table '" + COLOR_BAR_COLORMAP + "' read as "
                + (o == null ? "null" : o.getClass().getName()) + ", not a PredefinedLookupTable.");
        }
        return (PredefinedLookupTable) o;
    }

    private static String lookupTableName(Object o) {
        if (o instanceof NamedObject) {
            return ((NamedObject) o).getPresentationName();
        }
        return o == null ? "null" : o.getClass().getName();
    }

    private void provisionBodyDisplayer(Scene scene, String bodyName, Region fluid) {
        PartDisplayer pd;
        if (!scene.getDisplayerManager().hasDisplayer(bodyName)) {
            pd = scene.getDisplayerManager().createPartDisplayer(bodyName);
            pd.setPresentationName(bodyName);
            created(bodyName + " (PartDisplayer)");
        } else {
            Object d = scene.getDisplayerManager().getObject(bodyName);
            if (!(d instanceof PartDisplayer)) {
                throw new RuntimeException("run_macro: displayer '" + bodyName + "' is not a PartDisplayer.");
            }
            pd = (PartDisplayer) d;
            found(bodyName);
        }
        pd.setRepresentation(sim.getRepresentationManager().getDefaultFvRepresentation());
        for (int i = 0; i < WALL_BOUNDARIES.length; i++) {
            addPartOnce(bodyName, pd, boundary(fluid, WALL_BOUNDARIES[i]), WALL_BOUNDARIES[i]);
        }
        pd.setSurface(true);
        pd.setMesh(false);
        pd.setOutline(false);
        modified(bodyName, "Surface/Mesh/Outline", "(unread)", "true/false/false");
        pd.setColorMode(PartColorMode.CONSTANT);
        pd.setDisplayerColorColor(Color.GRAY);
        modified(bodyName, "Color", "(unread)", "CONSTANT, gray");
    }

    private void provisionTitle(String sceneName, Scene scene, String titleName, String text) {
        Object existingAnn = sim.getAnnotationManager().hasObject(titleName);
        SimpleAnnotation ann;
        if (existingAnn == null) {
            ann = sim.getAnnotationManager().createSimpleAnnotation();
            ann.setPresentationName(titleName);
            created(titleName + " (SimpleAnnotation)");
        } else {
            if (!(existingAnn instanceof SimpleAnnotation)) {
                throw new RuntimeException("run_macro: annotation '" + titleName + "' is not a SimpleAnnotation.");
            }
            ann = (SimpleAnnotation) existingAnn;
            found(titleName);
        }
        writeTitleText(titleName, ann, text);
        placeTitle(sceneName, scene, ann);
        applyTitleBand(sceneName, scene, titleName, ann);
    }

    private void writeTitleText(String titleName, SimpleAnnotation ann, String text) {
        String oldText = ann.getText();
        if (oldText == null || !text.equals(oldText)) {
            ann.setText(text);
            modified(titleName, "Text", String.valueOf(oldText), text);
        }
    }

    private void applyTitleBand(String sceneName, Scene scene, String titleName, SimpleAnnotation ann) {
        Object shadow = ann.getShadow();
        if (!Boolean.FALSE.equals(shadow)) {
            ann.setShadow(false);
            modified(titleName, "Shadow", String.valueOf(shadow), "false");
        } else {
            found(titleName + " Shadow already false");
        }

        Object p = scene.getAnnotationPropManager().getObject(titleName);
        if (!(p instanceof SimpleAnnotationProp)) {
            throw new RuntimeException("run_macro: prop of '" + titleName + "' in '" + sceneName + "' read as "
                + (p == null ? "null" : p.getClass().getName()) + ", not a SimpleAnnotationProp.");
        }
        SimpleAnnotationProp prop = (SimpleAnnotationProp) p;
        double[] pos = viewVector(prop.getPosition(), sceneName, titleName + " position");
        if (!near(pos, TITLE_POSITION)) {
            prop.setPosition(new DoubleVector(TITLE_POSITION));
            modified(titleName, "Position", vec(pos), vec(TITLE_POSITION));
        } else {
            found(titleName + " Position already " + vec(TITLE_POSITION));
        }
    }

    // Adding a part is additive: a re-run must not stack duplicates.
    private void addPartOnce(String owner, DisplayerBase disp, Object part, String label) {
        if (!(part instanceof NamedObject)) {
            throw new RuntimeException("run_macro: '" + label + "' cannot be shown in " + owner + ": not a NamedObject.");
        }
        NamedObject no = (NamedObject) part;
        if (disp.hasPart(no)) {
            found(owner + " already shows " + label);
            return;
        }
        disp.addPart(no);
        modified(owner, "Parts", "(without " + label + ")", "+" + label);
    }

    private void placeTitle(String sceneName, Scene scene, Annotation ann) {
        AnnotationPropManager apm = scene.getAnnotationPropManager();
        AnnotationProp prop = apm.hasPropForAnnotation(ann)
                            ? apm.getPropForAnnotation(ann)
                            : apm.createPropForAnnotation(ann);
        prop.setVisible(true);
        modified(ann.getPresentationName(), "Scene", "(unbound)", sceneName);
    }

    private void removeT3Leftovers() {
        for (int i = 0; i < LEFTOVER_SCENES.length; i++) {
            String name = LEFTOVER_SCENES[i];
            Scene sc = sim.getSceneManager().hasScene(name);
            if (sc == null) {
                log("prepare: leftover " + name + " absent");
                continue;
            }
            sim.getSceneManager().deleteScenes(new NeoObjectVector(new Object[] { sc }));
            if (sim.getSceneManager().hasScene(name) != null) {
                throw new RuntimeException("run_macro: leftover scene '" + name + "' still present after removal.");
            }
            leftoverRemoved(name);
        }
        for (int i = 0; i < LEFTOVER_ANNOTATIONS.length; i++) {
            String name = LEFTOVER_ANNOTATIONS[i];
            Object a = sim.getAnnotationManager().hasObject(name);
            if (a == null) {
                log("prepare: leftover " + name + " absent");
                continue;
            }
            if (!(a instanceof Annotation)) {
                throw new RuntimeException("run_macro: leftover '" + name + "' is not an Annotation.");
            }
            sim.getAnnotationManager().remove((Annotation) a);
            if (sim.getAnnotationManager().hasObject(name) != null) {
                throw new RuntimeException("run_macro: leftover annotation '" + name + "' still present after removal.");
            }
            leftoverRemoved(name);
        }
        for (int i = 0; i < LEFTOVER_TABLES.length; i++) {
            String name = LEFTOVER_TABLES[i];
            Object t = sim.getTableManager().hasTable(name);
            if (t == null) {
                log("prepare: leftover " + name + " absent");
                continue;
            }
            if (!(t instanceof Table)) {
                throw new RuntimeException("run_macro: leftover '" + name + "' is not a Table.");
            }
            sim.getTableManager().remove((Table) t);
            if (sim.getTableManager().hasTable(name) != null) {
                throw new RuntimeException("run_macro: leftover table '" + name + "' still present after removal.");
            }
            leftoverRemoved(name);
        }
    }

    private void leftoverRemoved(String name) {
        modified(name, "Object", "present", "removed");
        log("prepare: leftover " + name + " removed");
    }

    private void removeUnlistedLlmObjects() {
        List<Scene> scenes = new ArrayList<Scene>();
        for (Object o : sim.getSceneManager().getObjects()) {
            if (o instanceof Scene && isUnlisted(((Scene) o).getPresentationName(), new String[] { PLANE_SCENE })) {
                scenes.add((Scene) o);
            }
        }
        for (int i = 0; i < scenes.size(); i++) {
            String name = scenes.get(i).getPresentationName();
            sim.getSceneManager().deleteScenes(new NeoObjectVector(new Object[] { scenes.get(i) }));
            if (sim.getSceneManager().hasScene(name) != null) {
                throw new RuntimeException("run_macro: unlisted scene '" + name + "' still present after removal.");
            }
            unlistedRemoved(name, "scene");
        }

        Scene plane = viewScene(PLANE_SCENE);
        for (Object o : plane.getDisplayerManager().getObjects()) {
            String name = o instanceof NamedObject ? ((NamedObject) o).getPresentationName() : "";
            if (isUnlisted(name, new String[] { PLANE_DISP, PLANE_BODY })) {
                throw unlistedNotRemovable(name, "displayer of " + PLANE_SCENE);
            }
        }

        List<Annotation> annotations = new ArrayList<Annotation>();
        for (Object o : sim.getAnnotationManager().getObjects()) {
            if (o instanceof Annotation && isUnlisted(((Annotation) o).getPresentationName(), new String[] { PLANE_TITLE })) {
                annotations.add((Annotation) o);
            }
        }
        for (int i = 0; i < annotations.size(); i++) {
            String name = annotations.get(i).getPresentationName();
            sim.getAnnotationManager().remove(annotations.get(i));
            if (sim.getAnnotationManager().hasObject(name) != null) {
                throw new RuntimeException("run_macro: unlisted annotation '" + name + "' still present after removal.");
            }
            unlistedRemoved(name, "annotation");
        }

        String[] ownedTables = new String[PLANES.length];
        for (int p = 0; p < PLANES.length; p++) {
            ownedTables[p] = "LLM_table_" + PLANES[p];
        }
        List<Table> tables = new ArrayList<Table>();
        for (Object o : sim.getTableManager().getObjects()) {
            if (o instanceof Table && o instanceof NamedObject
                && isUnlisted(((NamedObject) o).getPresentationName(), ownedTables)) {
                tables.add((Table) o);
            }
        }
        for (int i = 0; i < tables.size(); i++) {
            String name = ((NamedObject) tables.get(i)).getPresentationName();
            sim.getTableManager().remove(tables.get(i));
            if (sim.getTableManager().hasTable(name) != null) {
                throw new RuntimeException("run_macro: unlisted table '" + name + "' still present after removal.");
            }
            unlistedRemoved(name, "table");
        }

        List<String> reports = new ArrayList<String>(Arrays.asList(OWNED_FIXED_REPORTS));
        for (int f = 0; f < FIELDS.length; f++) {
            for (int e = 0; e < EXTREMA.length; e++) {
                for (int p = 0; p < PLANES.length; p++) {
                    reports.add("LLM_" + FIELDS[f] + "_" + EXTREMA[e] + "_" + PLANES[p]);
                }
            }
        }
        requireNoUnlisted(sim.getReportManager().getObjects(), reports.toArray(new String[0]), "report");
        requireNoUnlisted(sim.getPartManager().getObjects(), new String[] { PROBE }, "part");
        requireNoUnlisted(sim.getFieldFunctionManager().getObjects(), new String[0], "field function");
        requireNoUnlisted(sim.getMonitorManager().getObjects(), new String[0], "monitor");
        requireNoUnlisted(sim.getSolverStoppingCriterionManager().getObjects(), new String[0], "stopping criterion");
        requireNoUnlisted(sim.getGlobalParameterManager().getObjects(), new String[0], "global parameter");
        requireNoUnlisted(meshCube().getCustomMeshControls().getObjects(), new String[] { PRISM_CONTROL },
            "custom mesh control of mesh_cube");
        log("no LLM_ object outside the closed list of " + OWNED_OBJECTS_EXPECTED);
    }

    private static boolean isUnlisted(String name, String[] owned) {
        return name != null && name.startsWith(LLM_PREFIX) && !Arrays.asList(owned).contains(name);
    }

    private void requireNoUnlisted(Collection<?> objects, String[] owned, String kind) {
        for (Object o : objects) {
            String name = o instanceof NamedObject ? ((NamedObject) o).getPresentationName() : "";
            if (isUnlisted(name, owned)) {
                throw unlistedNotRemovable(name, kind);
            }
        }
    }

    private RuntimeException unlistedNotRemovable(String name, String kind) {
        sim.println("run_macro: unlisted LLM_ object: " + name);
        return new RuntimeException("run_macro: " + kind + " '" + name + "' is an LLM_ object outside the closed "
            + "list of " + OWNED_OBJECTS_EXPECTED + " and this chain has no verified call to remove a " + kind
            + "; remove it by hand and record the call.");
    }

    private void unlistedRemoved(String name, String kind) {
        modified(name, "Object", "present", "removed");
        log("unlisted " + kind + " " + name + " removed");
    }

    private Scene viewScene(String name) {
        Scene sc = sim.getSceneManager().hasScene(name);
        if (sc == null) {
            sim.println("run_macro: missing owned object: " + name);
            throw new RuntimeException("run_macro: missing owned object '" + name + "'.");
        }
        return sc;
    }

    private ScalarDisplayer viewDisplayer(Scene sc, String name) {
        if (!sc.getDisplayerManager().hasDisplayer(name)) {
            sim.println("run_macro: missing owned object: " + name);
            throw new RuntimeException("run_macro: missing owned object '" + name + "'.");
        }
        Object d = sc.getDisplayerManager().getObject(name);
        if (!(d instanceof ScalarDisplayer)) {
            throw new RuntimeException("run_macro: displayer '" + name + "' is not a ScalarDisplayer.");
        }
        return (ScalarDisplayer) d;
    }

    private void fixPlaneCamera() {
        ensureParallel(PLANE_SCENE, viewScene(PLANE_SCENE));
    }

    // getProjectionMode returns Integer 1 for parallel, not VisProjectionMode.PARALLEL.
    private void ensureParallel(String sceneName, Scene sc) {
        Object mode = sc.getCurrentView().getProjectionMode();
        if (!isParallel(mode)) {
            sc.getCurrentView().setProjectionMode(VisProjectionMode.PARALLEL);
            modified(sceneName, "Projection", String.valueOf(mode), "PARALLEL");
        } else {
            found(sceneName + " Projection already PARALLEL");
        }
    }

    private static boolean isParallel(Object mode) {
        return Integer.valueOf(1).equals(mode) || VisProjectionMode.PARALLEL.equals(mode)
            || (mode != null && "PARALLEL".equalsIgnoreCase(mode.toString()));
    }

    private static double[] viewVector(Object o, String sceneName, String what) {
        double[] a = null;
        if (o instanceof DoubleVector) {
            a = ((DoubleVector) o).toDoubleArray();
        } else if (o instanceof double[]) {
            a = (double[]) o;
        }
        if (a == null || a.length != 3) {
            throw new RuntimeException("run_macro: " + what + " of '" + sceneName + "' read as "
                + (o == null ? "null" : o.getClass().getName()) + ", not three doubles.");
        }
        return a;
    }

    private static boolean near(double[] a, double[] b) {
        for (int i = 0; i < a.length; i++) {
            if (Math.abs(a[i] - b[i]) > 1.0e-9 * Math.max(1.0, Math.abs(b[i]))) {
                return false;
            }
        }
        return true;
    }

    private static String vec(double[] a) {
        StringBuilder sb = new StringBuilder("[");
        for (int i = 0; i < a.length; i++) {
            sb.append(i == 0 ? "" : ", ").append(a[i]);
        }
        return sb.append(']').toString();
    }

    private void fixColorbarRanges() {
        fixDisplayRange(PLANE_SCENE, PLANE_DISP, RANGE_PLANE_MIN, RANGE_PLANE_MAX);
    }

    private void fixDisplayRange(String sceneName, String dispName, double min, double max) {
        ScalarDisplayer sd = viewDisplayer(viewScene(sceneName), dispName);
        boolean wrote = false;

        Object auto = sd.getScalarDisplayQuantity().getAutoRange();
        if (!AutoRangeMode.NONE.equals(auto)) {
            sd.getScalarDisplayQuantity().setAutoRange(AutoRangeMode.NONE);
            modified(dispName, "Auto Range", String.valueOf(auto), "NONE");
            wrote = true;
        } else {
            found(dispName + " Auto Range already NONE");
        }

        double[] target = { min, max };
        double[] r = displayRange(sd, dispName);
        if (!near(r, target)) {
            sd.getScalarDisplayQuantity().setRange(new DoubleVector(target));
            modified(dispName, "Range", vec(r), vec(target));
            wrote = true;
        } else {
            found(dispName + " Range already " + vec(target));
        }

        double[] back = displayRange(sd, dispName);
        log("prepare: range " + dispName + " [" + back[0] + ", " + back[1] + "] "
            + (wrote ? "written" : "already set"));
        if (!near(back, target)) {
            throw new RuntimeException("run_macro: range of '" + dispName + "' read back as " + vec(back)
                + ", declared " + vec(target) + ".");
        }
    }

    private static double[] displayRange(ScalarDisplayer sd, String dispName) {
        Object o = sd.getScalarDisplayQuantity().getRange();
        double[] a = null;
        if (o instanceof DoubleVector) {
            a = ((DoubleVector) o).toDoubleArray();
        } else if (o instanceof double[]) {
            a = (double[]) o;
        }
        if (a == null || a.length != 2) {
            throw new RuntimeException("run_macro: range of '" + dispName + "' read as "
                + (o == null ? "null" : o.getClass().getName()) + ", not two doubles.");
        }
        return a;
    }

    private void doRun(Properties props) {
        int reTarget = requireIntProperty(props, "re_target");
        if (reTarget < 1 || reTarget > 9999) {
            throw new RuntimeException("run_macro: property 're_target' must be an integer in 1..9999, got " + reTarget + ".");
        }
        log("re_target=" + reTarget);
        Declarations decl = readDeclarations(props);
        UnsteadyConfig ucfg = props.getProperty("time_step_tU_over_D") == null ? null : readUnsteadyConfig(props);

        checkInheritedObjects();
        checkOwnedObjects();
        // Removed here so a point needs no new prepare, which would remesh and change the template sha256.
        removeUnlistedLlmObjects();

        ScalarGlobalParameter re = parameter("Re");
        double oldRe = re.getQuantity().getSIValue();
        re.getQuantity().setValue(reTarget);
        log("Re set: " + oldRe + " -> " + reTarget);

        ScalarGlobalParameter mu = parameter("mu");
        String muDef = mu.getQuantity().getDefinition();
        String muDefCompact = muDef == null ? "" : muDef.replace(" ", "");
        if (!MU_EXPRESSION.replace(" ", "").equals(muDefCompact)) {
            throw new RuntimeException("run_macro: parameter 'mu' does not hold the inherited expression "
                + MU_EXPRESSION + "; found '" + muDef + "'.");
        }
        precondition("mu holds " + MU_EXPRESSION);

        double dVal = parameter("D").getQuantity().getSIValue();
        double uVal = parameter("U").getQuantity().getSIValue();
        double rhoVal = parameter("rho").getQuantity().getSIValue();
        double muVal = mu.getQuantity().getSIValue();
        double massFlowScale = rhoVal * uVal * dVal * dVal;
        if (!(massFlowScale > 0.0) || Double.isInfinite(massFlowScale)) {
            throw new RuntimeException("run_macro: rho*U*D^2 = " + massFlowScale
                + " from parameters 'rho', 'U', 'D'; cannot make mdot dimensionless.");
        }
        long cells = cellCount();
        double[][] domainExtent = declaredDomain(props, true);
        if (ucfg != null) {
            doRunUnsteady(props, ucfg, reTarget, decl, dVal, uVal, rhoVal, muVal, cells, domainExtent);
            return;
        }

        ConvergenceState st = new ConvergenceState();

        int windowSamples = WINDOW_ITERATIONS / SAMPLING_INTERVAL;
        List<List<Double>> windowBuffer = new ArrayList<List<Double>>();
        for (int q = 0; q < QUANTITIES.length; q++) {
            windowBuffer.add(new ArrayList<Double>());
            st.pooled.add(new ArrayList<Double>());
            st.windows.add(new ArrayList<WindowStats>());
            st.last.add(Double.valueOf(Double.NaN));
        }

        List<String> extraNames = new ArrayList<String>();
        extraNames.addAll(Arrays.asList(COMPONENT_EXTRA_QUANTITIES));
        extraNames.addAll(Arrays.asList(MEAN_EXTRA_QUANTITIES));
        extraNames.addAll(Arrays.asList(MIN_EXTRA_QUANTITIES));
        extraNames.addAll(Arrays.asList(MAX_EXTRA_QUANTITIES));
        extraNames.addAll(Arrays.asList(planeExtremeReportNames("min")));
        extraNames.addAll(Arrays.asList(planeExtremeReportNames("max")));
        Map<String, List<Double>> extraWindowBuffer = new LinkedHashMap<String, List<Double>>();
        for (int i = 0; i < extraNames.size(); i++) {
            String name = extraNames.get(i);
            extraWindowBuffer.put(name, new ArrayList<Double>());
            st.extraPooled.put(name, new ArrayList<Double>());
        }
        extraWindowBuffer.put("mass_imbalance", new ArrayList<Double>());
        st.extraPooled.put("mass_imbalance", new ArrayList<Double>());

        disableInheritedAsymptoticCriteria();

        disableStopFileCriteria();
        ensureStepCeiling();

        String simOwnPath = sim.getSessionPath();

        SimulationIterator it = sim.getSimulationIterator();
        long t0 = System.nanoTime();
        int iterations = it.getCurrentIteration();
        int nextWindowEnd = DISCARD_ITERATIONS + WINDOW_ITERATIONS;

        StringBuilder monitorHistoryCsv = new StringBuilder();
        monitorHistoryCsv.append("iteration,cd,cl,cy,cp_base,mass_imbalance");
        for (int i = 0; i < extraNames.size(); i++) {
            monitorHistoryCsv.append(',').append(extraNames.get(i));
        }
        monitorHistoryCsv.append('\n');

        while (st.status == null) {
            it.step(SAMPLING_INTERVAL, true);
            iterations = it.getCurrentIteration();

            double[] x = new double[QUANTITIES.length];
            for (int q = 0; q < QUANTITIES.length; q++) {
                x[q] = value(QUANTITIES[q]);
                st.last.set(q, Double.valueOf(x[q]));
            }
            double mi = value("mass_imbalance");
            double[] extraX = new double[extraNames.size()];
            for (int i = 0; i < extraNames.size(); i++) {
                extraX[i] = value(extraNames.get(i));
            }
            monitorHistoryCsv.append(iterations).append(',').append(x[0]).append(',').append(x[1])
                .append(',').append(x[2]).append(',').append(x[3]).append(',').append(mi);
            for (int i = 0; i < extraX.length; i++) {
                monitorHistoryCsv.append(',').append(extraX[i]);
            }
            monitorHistoryCsv.append('\n');

            boolean nan = Double.isNaN(mi) || Double.isInfinite(mi);
            for (int q = 0; q < QUANTITIES.length && !nan; q++) {
                nan = Double.isNaN(x[q]) || Double.isInfinite(x[q]);
            }
            if (nan) {
                st.status = "diverged";
                st.stopReason = "NaN / mass imbalance " + num(mi) + " at iteration " + iterations + ".";
                break;
            }
            if (iterations >= MASS_IMBALANCE_GRACE_ITERATIONS && Math.abs(mi) > MASS_IMBALANCE_LIMIT) {
                st.status = "diverged";
                st.stopReason = "NaN / mass imbalance " + mi + " at iteration " + iterations + ".";
                break;
            }

            if (iterations <= DISCARD_ITERATIONS) {
                continue;
            }
            for (int q = 0; q < QUANTITIES.length; q++) {
                windowBuffer.get(q).add(Double.valueOf(x[q]));
            }
            for (int i = 0; i < extraNames.size(); i++) {
                extraWindowBuffer.get(extraNames.get(i)).add(Double.valueOf(extraX[i]));
            }
            extraWindowBuffer.get("mass_imbalance").add(Double.valueOf(mi));
            if (iterations < nextWindowEnd) {
                continue;
            }

            closeWindow(st, windowBuffer, windowSamples);
            for (Map.Entry<String, List<Double>> e : extraWindowBuffer.entrySet()) {
                List<Double> buf = e.getValue();
                st.extraPooled.get(e.getKey()).addAll(buf);
                buf.clear();
            }
            nextWindowEnd += WINDOW_ITERATIONS;
            int k = st.windowsClosed;
            int endK = DISCARD_ITERATIONS + k * WINDOW_ITERATIONS;

            boolean allBelowFloor = true;
            for (int q = 0; q < QUANTITIES.length; q++) {
                WindowStats wk = st.windows.get(q).get(k - 1);
                if (!(wk.sd <= CONVERGED_SD * Math.max(Math.abs(wk.mean), 1.0))) {
                    allBelowFloor = false;
                }
            }
            if (allBelowFloor) {
                st.status = "converged";
                st.stopReason = "All four coefficients below the steady floor at iteration " + endK + ".";
                break;
            }

            if (k >= 2) {
                boolean allPass = true;
                double maxDriftOverSe = 0.0;
                for (int q = 0; q < QUANTITIES.length; q++) {
                    gateQuantity(st, q, k);
                    if (!st.pass[q]) {
                        allPass = false;
                    }
                    if (!Double.isNaN(st.driftOverSe[q]) && st.driftOverSe[q] > maxDriftOverSe) {
                        maxDriftOverSe = st.driftOverSe[q];
                    }
                }
                if (allPass) {
                    st.status = "stationary";
                    st.stopReason = "Window statistics of cd, cl, cy, cp_base stationary between iterations "
                        + (endK - 2 * WINDOW_ITERATIONS) + "-" + (endK - WINDOW_ITERATIONS)
                        + " and " + (endK - WINDOW_ITERATIONS) + "-" + endK
                        + " (max drift/SE = " + maxDriftOverSe + ").";
                    break;
                }
            }

            if (k >= MAX_WINDOWS) {
                int failed = 0;
                for (int q = 0; q < QUANTITIES.length; q++) {
                    if (!st.pass[q]) {
                        failed = q;
                        break;
                    }
                }
                st.status = "no_steady_state";
                st.stopReason = noSteadyStateReason(st, failed, k, endK);
                break;
            }
        }
        st.iterations = iterations;
        publish(st);

        double wallclockSolveS = (System.nanoTime() - t0) / 1.0e9;
        log("wallclock_solve_s=" + wallclockSolveS);
        log("status=" + st.status);
        log("stop_reason=" + st.stopReason);

        String nnnn = four(reTarget);
        File outDir = sessionRelativeDir(WORK_DIR + File.separator + "cube_re" + nnnn);
        Double baseSizeOverD = props.getProperty("base_size_over_D") == null ? null
            : Double.valueOf(optionalPositiveDouble(props, "base_size_over_D", BASE_SIZE_OVER_D_DEFAULT));
        String json = buildSummaryJson(reTarget, decl, dVal, uVal, rhoVal, muVal, cells, domainExtent, st,
            baseSizeOverD);
        writeTextFile(new File(outDir, "summary.json"), json);
        log("summary.json written");
        writeTextFile(new File(outDir, "monitor_history_re" + nnnn + ".csv"), monitorHistoryCsv.toString());
        log("monitor_history_re" + nnnn + ".csv written");

        // Guarded: a save in this position has thrown.
        saveUnderOwnName(simOwnPath);

        writeRunLog(runRunLogBody(reTarget, st, wallclockSolveS), outDir);
    }

    private static final class UnsteadyConfig {
        double dtOverD;
        double discardOverD;
        double endOverD;
        double residualBelow;
        int innerMax;
        String initialField;
    }

    private static final String[] MEAN_FF_NAMES = {
        "LLM_mean_cp", "LLM_mean_u_over_U", "LLM_mean_v_over_U", "LLM_mean_w_over_U"
    };
    private static final String[] MEAN_FF_SOURCES = { "cp", "u_over_U", "v_over_U", "w_over_U" };
    private static final String[] PRESSURE_SOURCES = { "Pressure", "StaticPressure" };
    private static final String[] UNSTEADY_REPORTS = { "cd", "cy", "cl", "cp_base", "mdot_in", "mdot_out" };
    private static final String[] PLANE_CANONICAL = { "x_D", "y_D", "z_D", "cp", "u_over_U", "v_over_U", "w_over_U" };
    private static final String WAKE_LINE = "LLM_line_wake";
    private static final String WAKE_TABLE = "LLM_table_line_wake";
    private static final int WAKE_LINE_POINTS = 291;
    private static final String HISTORY_HEADER =
        "step,t_U_over_D,inner_iterations,inner_cap_hit,cd,cy,cz,cp_base,mdot_in,mdot_out,"
        + "courant_max,courant_mean";

    private double unsteadyNumber(Properties p, String key) {
        String s = p.getProperty(key);
        if (s == null) {
            throw new RuntimeException("run_macro: missing property '" + key + "'.");
        }
        double v;
        try {
            v = Double.parseDouble(s.trim());
        } catch (NumberFormatException e) {
            throw new RuntimeException("run_macro: property '" + key + "' is not a number: '" + s + "'.");
        }
        if (Double.isNaN(v) || Double.isInfinite(v)) {
            throw new RuntimeException("run_macro: property '" + key + "' is not finite: '" + s + "'.");
        }
        return v;
    }

    private UnsteadyConfig readUnsteadyConfig(Properties p) {
        UnsteadyConfig c = new UnsteadyConfig();
        c.dtOverD = unsteadyNumber(p, "time_step_tU_over_D");
        c.discardOverD = unsteadyNumber(p, "discard_tU_over_D");
        c.endOverD = unsteadyNumber(p, "end_tU_over_D");
        c.residualBelow = unsteadyNumber(p, "inner_residual_below");
        double im = unsteadyNumber(p, "inner_iterations_max");
        if (!(c.dtOverD > 0.0)) {
            throw new RuntimeException("run_macro: time_step_tU_over_D must be positive: " + c.dtOverD);
        }
        if (!(c.discardOverD >= 0.0) || !(c.endOverD > c.discardOverD)) {
            throw new RuntimeException("run_macro: need 0 <= discard_tU_over_D < end_tU_over_D: "
                + c.discardOverD + ", " + c.endOverD);
        }
        if (!(c.residualBelow > 0.0)) {
            throw new RuntimeException("run_macro: inner_residual_below must be positive: " + c.residualBelow);
        }
        if (im != Math.rint(im) || im < 1.0 || im > 100000.0) {
            throw new RuntimeException("run_macro: inner_iterations_max must be a whole number >= 1: " + im);
        }
        c.innerMax = (int) im;
        String init = p.getProperty("initial_field");
        c.initialField = init == null ? "uniform" : init.trim();
        if (!"uniform".equals(c.initialField)) {
            throw new RuntimeException("run_macro: initial_field '" + c.initialField + "' is not supported;"
                + " only 'uniform' is (no call to load a solution from a .sim has been identified).");
        }
        return c;
    }

    private static final String COURANT_FUNCTION_NAME = "CourantNumber";
    private static final String COURANT_PRESENTATION_NAME = "Courant Number";

    private FieldFunction findCourantFunction() {
        for (Object o : sim.getFieldFunctionManager().getObjects()) {
            if (o instanceof CourantNumberFunction) {
                return (FieldFunction) o;
            }
        }
        Object byName = sim.getFieldFunctionManager().getFunction(COURANT_FUNCTION_NAME);
        if (!isMissingFieldFunction(byName) && byName instanceof FieldFunction) {
            return (FieldFunction) byName;
        }
        for (Object o : sim.getFieldFunctionManager().getObjects()) {
            if (o instanceof FieldFunction) {
                FieldFunction f = (FieldFunction) o;
                if (COURANT_FUNCTION_NAME.equals(f.getFunctionName())
                        || COURANT_PRESENTATION_NAME.equals(f.getPresentationName())) {
                    return f;
                }
            }
        }
        return null;
    }

    private static String meanPlaceholder(String source) {
        return "{@MEAN_" + source + "@}";
    }

    private static String velocityComponentSource(int comp) {
        return "Velocity[" + comp + "]";
    }

    private static int velocityComponentIndex(String source) {
        for (int c = 0; c < 3; c++) {
            if (velocityComponentSource(c).equals(source)) {
                return c;
            }
        }
        return -1;
    }

    static boolean velocityVectorLeft(String def) {
        if (def == null) {
            return false;
        }
        String rest = def;
        for (int comp = 0; comp < 3; comp++) {
            rest = rest.replace("$${Velocity}[" + comp + "]", "").replace("$$Velocity[" + comp + "]", "");
        }
        return rest.contains("Velocity");
    }

    private static String meanMonitorName(String source) {
        int c = velocityComponentIndex(source);
        return "LLM_mean_" + (c >= 0 ? "Velocity_" + "xyz".charAt(c) : source);
    }

    private Report ensureReport(String name, Class<? extends Report> cls) {
        if (reportExists(name)) {
            found(name);
            return report(name);
        }
        Report r = sim.getReportManager().createReport(cls);
        r.setPresentationName(name);
        created(name + " (" + cls.getSimpleName() + ")");
        return r;
    }

    private void doRunUnsteady(Properties props, UnsteadyConfig c, int reTarget, Declarations decl,
            double dVal, double uVal, double rhoVal, double muVal, long cells, double[][] domainExtent) {
        double timeScale = dVal / uVal;
        if (!(timeScale > 0.0) || Double.isInfinite(timeScale)) {
            throw new RuntimeException("run_macro: D/U = " + timeScale + "; cannot make time dimensionless.");
        }
        double dtSI = c.dtOverD * timeScale;
        double endSI = c.endOverD * timeScale;
        double discardSI = c.discardOverD * timeScale;
        double stepsD = Math.ceil(c.endOverD / c.dtOverD - 1.0e-9);
        if (!(stepsD >= 1.0) || stepsD > 50000000.0) {
            throw new RuntimeException("run_macro: end/time step gives " + stepsD + " steps.");
        }
        int nSteps = (int) stepsD;
        double massFlowScale = rhoVal * uVal * dVal * dVal;
        if (!(massFlowScale > 0.0) || Double.isInfinite(massFlowScale)) {
            throw new RuntimeException("run_macro: rho*U*D^2 = " + massFlowScale + "; cannot make mdot dimensionless.");
        }
        // A Field Mean Monitor takes only scalar functions; 2606 rejects Velocity.
        List<String> meanSources = new ArrayList<String>();
        String[] meanDefs = new String[MEAN_FF_SOURCES.length];
        for (int i = 0; i < MEAN_FF_SOURCES.length; i++) {
            UserFieldFunction src = userFieldFunctionOrNull(MEAN_FF_SOURCES[i]);
            if (src == null) {
                throw new RuntimeException("run_macro: missing field function '" + MEAN_FF_SOURCES[i] + "'.");
            }
            FieldFunctionTypeOption.Type srcType = src.getTypeAsEnum();
            if (srcType != FieldFunctionTypeOption.Type.SCALAR
                    && srcType != FieldFunctionTypeOption.Type.RELATIVE_SCALAR) {
                throw new RuntimeException("run_macro: field function '" + MEAN_FF_SOURCES[i] + "' is of type "
                    + srcType + "; its mean needs a scalar function.");
            }
            String def = src.getDefinition();
            String built = def;
            boolean any = false;
            if (i == 0) {
                for (int k = 0; def != null && k < PRESSURE_SOURCES.length; k++) {
                    if (def.contains("{" + PRESSURE_SOURCES[k] + "}")) {
                        any = true;
                        built = built.replace("{" + PRESSURE_SOURCES[k] + "}", meanPlaceholder(PRESSURE_SOURCES[k]));
                        meanSources.add(PRESSURE_SOURCES[k]);
                    }
                }
            } else {
                for (int comp = 0; def != null && comp < 3; comp++) {
                    String srcName = velocityComponentSource(comp);
                    String[] forms = { "$${Velocity}[" + comp + "]", "$$Velocity[" + comp + "]" };
                    for (int f = 0; f < forms.length; f++) {
                        if (built.contains(forms[f])) {
                            any = true;
                            built = built.replace(forms[f], "$" + meanPlaceholder(srcName));
                            if (!meanSources.contains(srcName)) {
                                meanSources.add(srcName);
                            }
                        }
                    }
                }
                if (any && velocityVectorLeft(def)) {
                    throw new RuntimeException("run_macro: field function '" + MEAN_FF_SOURCES[i]
                        + "' uses Velocity other than as a component $${Velocity}[0..2]; a Field Mean Monitor"
                        + " cannot take a vector, so its mean cannot be built. Definition: " + def);
                }
            }
            if (!any) {
                String want = i == 0 ? "{Pressure} or {StaticPressure}" : "$${Velocity}[0..2]";
                throw new RuntimeException("run_macro: field function '" + MEAN_FF_SOURCES[i]
                    + "' contains none of " + want + "; its mean cannot be built. Definition: " + def);
            }
            meanDefs[i] = built;
        }
        List<FieldFunction> meanSourceFfs = new ArrayList<FieldFunction>();
        FieldFunction velocityFf = null;
        for (int i = 0; i < meanSources.size(); i++) {
            String name = meanSources.get(i);
            int comp = velocityComponentIndex(name);
            FieldFunction ff;
            if (comp >= 0) {
                if (velocityFf == null) {
                    Object o = sim.getFieldFunctionManager().getFunction("Velocity");
                    if (isMissingFieldFunction(o) || !(o instanceof FieldFunction)) {
                        throw new RuntimeException("run_macro: unsteady mode needs field function 'Velocity'"
                            + " for its component means; it is missing.");
                    }
                    velocityFf = (FieldFunction) o;
                }
                ff = velocityFf.getComponentFunction(comp);
                if (ff == null) {
                    throw new RuntimeException("run_macro: Velocity.getComponentFunction(" + comp + ") returned null.");
                }
            } else {
                Object o = sim.getFieldFunctionManager().getFunction(name);
                if (isMissingFieldFunction(o) || !(o instanceof FieldFunction)) {
                    throw new RuntimeException("run_macro: unsteady mode needs field function '" + name
                        + "' for its mean; it is missing.");
                }
                ff = (FieldFunction) o;
            }
            FieldFunctionTypeOption.Type type = ff.getTypeAsEnum();
            if (type != FieldFunctionTypeOption.Type.SCALAR && type != FieldFunctionTypeOption.Type.RELATIVE_SCALAR) {
                throw new RuntimeException("run_macro: mean source '" + name + "' ('" + ff.getPresentationName()
                    + "') is of type " + type + "; a Field Mean Monitor takes only scalar functions.");
            }
            meanSourceFfs.add(ff);
            String srcLine = "unsteady: scalar mean source " + name + " ('" + ff.getPresentationName() + "', "
                + ff.getFunctionName() + ")";
            precondition(srcLine);
            log(srcLine);
        }
        for (int i = 0; i < UNSTEADY_REPORTS.length; i++) {
            if (!reportExists(UNSTEADY_REPORTS[i])) {
                throw new RuntimeException("run_macro: unsteady mode needs report '" + UNSTEADY_REPORTS[i]
                    + "'; it is missing.");
            }
            precondition("unsteady: report " + UNSTEADY_REPORTS[i]);
        }
        for (int i = 0; i < PLANES.length; i++) {
            Object t = sim.getTableManager().hasTable("LLM_table_" + PLANES[i]);
            if (!(t instanceof XyzInternalTable)) {
                throw new RuntimeException("run_macro: missing table LLM_table_" + PLANES[i] + ".");
            }
        }
        Region fluid = region("fluid");
        Object continuum = sim.getContinuumManager().getObject("fluid_physics");
        if (!(continuum instanceof PhysicsContinuum)) {
            throw new RuntimeException("run_macro: 'fluid_physics' is not a PhysicsContinuum.");
        }
        PhysicsContinuum phys = (PhysicsContinuum) continuum;
        if (phys.getModelManager().hasModel(LaminarModel.class) == null) {
            throw new RuntimeException("run_macro: unsteady mode needs the Laminar model; the continuum does not have it.");
        }
        List<Object> residuals = new ArrayList<Object>();
        for (Object o : sim.getMonitorManager().getObjects()) {
            if (o instanceof ResidualMonitor) {
                residuals.add(o);
            }
        }
        if (residuals.isEmpty()) {
            throw new RuntimeException("run_macro: no residual monitor; the inner convergence criterion cannot be set.");
        }
        String simOwnPath = sim.getSessionPath();
        log("unsteady: dt=" + dtSI + " s, end=" + endSI + " s, discard=" + discardSI + " s, steps=" + nSteps);

        if (phys.getModelManager().hasModel(SteadyModel.class) != null) {
            phys.disableModel(phys.getModelManager().getModel(SteadyModel.class));
            modified("fluid_physics", "Time model", "Steady", "off");
        }
        if (phys.getModelManager().hasModel(ImplicitUnsteadyModel.class) == null) {
            phys.enable(ImplicitUnsteadyModel.class);
            modified("fluid_physics", "Time model", "off", "Implicit Unsteady");
        }
        ImplicitUnsteadySolver us = (ImplicitUnsteadySolver) sim.getSolverManager().getSolver(ImplicitUnsteadySolver.class);
        us.getTimeDiscretizationOption().setSelected(TimeDiscretizationOption.Type.SECOND_ORDER);
        modified("Implicit Unsteady", "Temporal Discretization", "(unread)", "2nd-order");
        us.setTimeStep(dtSI);
        double dtRead = us.getTimeStep().getSIValue();
        if (Math.abs(dtRead - dtSI) > 1.0e-9 * Math.abs(dtSI)) {
            throw new RuntimeException("run_macro: time step reads back " + dtRead + " after setting " + dtSI + " (SI).");
        }
        modified("Implicit Unsteady", "Time-Step", "(unread)", dtSI + " s");

        // The Courant function is listed only under an unsteady continuum.
        FieldFunction courant = findCourantFunction();
        String courantNote = null;
        if (courant == null) {
            courantNote = "no Courant number field function (class CourantNumberFunction, function name "
                + COURANT_FUNCTION_NAME + ", presentation name " + COURANT_PRESENTATION_NAME
                + ") after enabling Implicit Unsteady; courant_max and courant_mean are empty";
            unresolved(courantNote);
            log("WARNING: " + courantNote);
        } else {
            precondition("unsteady: field function " + courant.getPresentationName()
                + " (" + courant.getFunctionName() + ")");
        }

        disableInheritedAsymptoticCriteria();
        disableStopFileCriteria();
        for (SolverStoppingCriterion sc : sim.getSolverStoppingCriterionManager().getObjects()) {
            if (sc instanceof PhysicalTimeStoppingCriterion) {
                ((PhysicalTimeStoppingCriterion) sc).setMaximumTime(endSI);
                sc.setIsUsed(true);
                sc.getLogicalOption().setSelected(SolverStoppingCriterionLogicalOption.Type.OR);
                modified(sc.getPresentationName(), "Maximum Physical Time", "(unread)", endSI + " s");
            } else if (sc instanceof InnerIterationStoppingCriterion) {
                ((InnerIterationStoppingCriterion) sc).setMaximumNumberInnerIterations(c.innerMax);
                sc.setIsUsed(true);
                sc.getLogicalOption().setSelected(SolverStoppingCriterionLogicalOption.Type.OR);
                modified(sc.getPresentationName(), "Maximum Inner Iterations", "(unread)", String.valueOf(c.innerMax));
            }
        }
        for (Object o : residuals) {
            ResidualMonitor rm = (ResidualMonitor) o;
            String cname = "LLM_inner_" + rm.getPresentationName();
            SolverStoppingCriterion existing = sim.getSolverStoppingCriterionManager().hasSolverStoppingCriterion(cname);
            MonitorIterationStoppingCriterion mc;
            if (existing instanceof MonitorIterationStoppingCriterion) {
                mc = (MonitorIterationStoppingCriterion) existing;
                found(cname);
            } else {
                mc = sim.getSolverStoppingCriterionManager().createIterationStoppingCriterion(rm);
                mc.setPresentationName(cname);
                created(cname + " (MonitorIterationStoppingCriterion)");
            }
            mc.getCriterionOption().setSelected(MonitorIterationStoppingCriterionOption.Type.MINIMUM);
            ((MonitorIterationStoppingCriterionMinLimitType) mc.getCriterionType()).getLimit().setValue(c.residualBelow);
            mc.setInnerIterationCriterion(true);
            mc.setOuterIterationCriterion(false);
            mc.getLogicalOption().setSelected(SolverStoppingCriterionLogicalOption.Type.AND);
            mc.setIsUsed(true);
            modified(cname, "Minimum", "(unread)", String.valueOf(c.residualBelow));
        }
        Object maxSteps = sim.getSolverStoppingCriterionManager().hasObject("Maximum Steps");
        if (maxSteps instanceof StepStoppingCriterion) {
            StepStoppingCriterion ms = (StepStoppingCriterion) maxSteps;
            int was = ms.getMaximumNumberSteps();
            if (was < nSteps + 10) {
                ms.setMaximumNumberSteps(nSteps + 10);
                modified("Maximum Steps", "Maximum Steps", String.valueOf(was), String.valueOf(nSteps + 10));
            }
        }

        if (courant != null) {
            Report cmaxR = ensureReport("LLM_courant_max", MaxReport.class);
            ((MaxReport) cmaxR).setFieldFunction(courant);
            addPartToReport("LLM_courant_max", (AnalysisReport) cmaxR, fluid);
            Report cmeanR = ensureReport("LLM_courant_mean", VolumeAverageReport.class);
            ((VolumeAverageReport) cmeanR).setFieldFunction(courant);
            addPartToReport("LLM_courant_mean", (AnalysisReport) cmeanR, fluid);
        }

        sim.getSolution().initializeSolution();
        log("solution initialised (uniform)");

        String nnnn = four(reTarget);
        File outDir = sessionRelativeDir(WORK_DIR + File.separator + "cube_re" + nnnn);
        File histFile = new File(outDir, "history_unsteady.csv");
        SimulationIterator it = sim.getSimulationIterator();
        java.util.Set<String> baseline = new HashSet<String>();
        Map<String, List<String>> meanAppeared = new LinkedHashMap<String, List<String>>();
        boolean meanOn = false;
        int steps = 0;
        int capHits = 0;
        int innerAbove1 = 0;
        double courantWinMax = Double.NaN;
        double courantWinMeanSum = 0.0;
        int courantWinSteps = 0;
        String stopReason = "end_time_reached";
        long t0 = System.nanoTime();
        BufferedWriter hw = null;
        try {
            hw = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(histFile), StandardCharsets.UTF_8));
            hw.write(HISTORY_HEADER + "\n");
            hw.flush();
            while (steps < nSteps) {
                double tNow = sim.getSolution().getPhysicalTime();
                if (tNow >= endSI - 0.5 * dtSI) {
                    break;
                }
                if (!meanOn && tNow >= discardSI - 0.5 * dtSI) {
                    for (Object o : sim.getFieldFunctionManager().getObjects()) {
                        baseline.add(((FieldFunction) o).getFunctionName());
                    }
                    for (int i = 0; i < meanSources.size(); i++) {
                        String src = meanSources.get(i);
                        String mname = meanMonitorName(src);
                        java.util.Set<String> before = new HashSet<String>();
                        for (Object o : sim.getFieldFunctionManager().getObjects()) {
                            before.add(((FieldFunction) o).getFunctionName());
                        }
                        FieldMeanMonitor fm = sim.getMonitorManager().createMonitor(FieldMeanMonitor.class);
                        fm.setPresentationName(mname);
                        fm.setFieldFunction(meanSourceFfs.get(i));
                        Collection<star.base.neo.NamedObject> objs = new ArrayList<star.base.neo.NamedObject>();
                        objs.add((star.base.neo.NamedObject) fluid);
                        fm.setObjects(objs);
                        fm.resetData();
                        created(mname + " (FieldMeanMonitor) of " + src);
                        List<String> appeared = new ArrayList<String>();
                        for (Object o : sim.getFieldFunctionManager().getObjects()) {
                            String n = ((FieldFunction) o).getFunctionName();
                            if (!before.contains(n)) {
                                appeared.add(n);
                            }
                        }
                        meanAppeared.put(src, appeared);
                        log(mname + ": new field functions " + appeared);
                    }
                    meanOn = true;
                    log("field means started at t=" + tNow / timeScale + " tU/D");
                }
                int before = it.getCurrentIteration();
                it.step(1, true);
                int inner = it.getCurrentIteration() - before;
                steps++;
                double tAfter = sim.getSolution().getPhysicalTime();
                // No residual is readable: converging on the last allowed inner iteration counts as a cap hit.
                boolean cap = inner >= c.innerMax;
                if (cap) {
                    capHits++;
                }
                if (inner > 1) {
                    innerAbove1++;
                }
                double cd = value("cd");
                double cy = value("cy");
                double cz = value("cl");
                double cpb = value("cp_base");
                double min = value("mdot_in") / massFlowScale;
                double mout = value("mdot_out") / massFlowScale;
                double cmax = courant == null ? 0.0 : value("LLM_courant_max");
                double cmean = courant == null ? 0.0 : value("LLM_courant_mean");
                String courantCols = courant == null ? "," : cmax + "," + cmean;
                if (courant != null && meanOn) {
                    courantWinMax = Double.isNaN(courantWinMax) ? cmax : Math.max(courantWinMax, cmax);
                    courantWinMeanSum += cmean;
                    courantWinSteps++;
                }
                hw.write(steps + "," + (tAfter / timeScale) + "," + inner + "," + (cap ? 1 : 0) + "," + cd + ","
                    + cy + "," + cz + "," + cpb + "," + min + "," + mout + "," + courantCols + "\n");
                hw.flush();
                double[] chk = { cd, cy, cz, cpb, min, mout, cmax, cmean };
                boolean bad = false;
                for (int i = 0; i < chk.length; i++) {
                    bad = bad || Double.isNaN(chk[i]) || Double.isInfinite(chk[i]);
                }
                if (bad) {
                    stopReason = "diverged at step " + steps + ", t=" + (tAfter / timeScale) + " tU/D";
                    break;
                }
                if (!(tAfter > tNow)) {
                    stopReason = "physical time did not advance at step " + steps;
                    break;
                }
            }
        } catch (java.io.IOException e) {
            throw new RuntimeException("run_macro: could not write " + histFile.getName() + ": " + e.getMessage());
        } finally {
            if (hw != null) {
                try { hw.close(); } catch (java.io.IOException e) { }
            }
        }
        double machineTimeS = (System.nanoTime() - t0) / 1.0e9;
        double finalT = sim.getSolution().getPhysicalTime() / timeScale;
        log("unsteady loop ended: " + stopReason + "; steps=" + steps + "; t=" + finalT + " tU/D");
        if (steps > 0 && innerAbove1 == 0 && c.innerMax > 1) {
            unresolved("inner_iterations is 1 in every step although the cap is " + c.innerMax
                + "; the iteration counter may count time steps, so the column may not be the inner count");
        }

        boolean ended = stopReason.equals("end_time_reached");
        if (ended) {
            try {
                exportUnsteadyFields(outDir, meanOn, baseline, meanAppeared, meanDefs, meanSources, meanSourceFfs, dVal);
            } catch (RuntimeException e) {
                unresolved("end-of-run export failed: " + e.getMessage());
                log("WARNING: end-of-run export failed: " + e.getMessage());
            }
        } else {
            unresolved("end-of-run exports skipped: " + stopReason);
        }

        Double baseSizeOverD = props.getProperty("base_size_over_D") == null ? null
            : Double.valueOf(optionalPositiveDouble(props, "base_size_over_D", BASE_SIZE_OVER_D_DEFAULT));
        StringBuilder sb = new StringBuilder();
        sb.append("{\n");
        appendSummaryHead(sb, reTarget, decl, dVal, uVal, rhoVal, muVal, cells, domainExtent, baseSizeOverD);
        sb.append("  \"run\": {\n");
        sb.append("    \"mode\": \"unsteady\",\n");
        sb.append("    \"time_step_tU_over_D\": ").append(num(c.dtOverD)).append(",\n");
        sb.append("    \"discard_tU_over_D\": ").append(num(c.discardOverD)).append(",\n");
        sb.append("    \"end_tU_over_D\": ").append(num(c.endOverD)).append(",\n");
        sb.append("    \"inner_iterations_max\": ").append(c.innerMax).append(",\n");
        sb.append("    \"inner_residual_below\": ").append(num(c.residualBelow)).append(",\n");
        sb.append("    \"initial_field\": ").append(str(c.initialField)).append(",\n");
        sb.append("    \"steps\": ").append(steps).append(",\n");
        sb.append("    \"final_tU_over_D\": ").append(num(finalT)).append(",\n");
        sb.append("    \"stop_reason\": ").append(str(stopReason)).append(",\n");
        sb.append("    \"machine_time_s\": ").append(num(machineTimeS)).append(",\n");
        sb.append("    \"inner_cap_fraction\": ").append(num(steps == 0 ? Double.NaN : (double) capHits / steps)).append(",\n");
        sb.append("    \"courant_note\": ").append(str(courantNote)).append("\n");
        sb.append("  },\n");
        // The courant_definition formula is the text of the 2606 API doc of star.flow.CourantNumberFunction.
        sb.append("  \"time_step\": {\n");
        sb.append("    \"tU_over_L\": ").append(num(c.dtOverD)).append(",\n");
        sb.append("    \"steps_per_period\": null,\n");
        sb.append("    \"courant_max\": ").append(num(courantWinMax)).append(",\n");
        sb.append("    \"courant_mean\": ")
          .append(num(courantWinSteps == 0 ? Double.NaN : courantWinMeanSum / courantWinSteps)).append(",\n");
        sb.append("    \"courant_statistic\": ").append(str(courantWinSteps == 0 ? null
            : "max of the cell maximum and mean of the volume mean over the " + courantWinSteps
              + " time steps from discard_tU_over_D to final_tU_over_D")).append(",\n");
        sb.append("    \"courant_definition\": ").append(str(courant == null ? null
            : "Simcenter STAR-CCM+ field function '" + courant.getPresentationName() + "' ("
              + courant.getFunctionName() + ", " + courant.getClass().getSimpleName()
              + "): the convective Courant number, V*dt/dx, per cell")).append("\n");
        sb.append("  }\n");
        sb.append("}\n");
        writeTextFile(new File(outDir, "summary.json"), sb.toString());
        log("summary.json written");

        saveUnderOwnName(simOwnPath);

        StringBuilder lb = new StringBuilder();
        lb.append("run_macro run_log -- mode=run (unsteady)").append('\n');
        lb.append("re_target=").append(reTarget).append('\n');
        lb.append("steps=").append(steps).append('\n');
        lb.append("final_tU_over_D=").append(finalT).append('\n');
        lb.append("stop_reason=").append(stopReason).append('\n');
        lb.append("machine_time_s=").append(machineTimeS).append('\n');
        appendList(lb, "PRECONDITIONS CHECKED", preconditionsChecked);
        appendList(lb, "OBJECTS CREATED", createdObjects);
        appendList(lb, "OBJECTS MODIFIED (name | property | old | new)", modifiedObjects);
        appendList(lb, "TRACE", logLines);
        appendList(lb, "UNRESOLVED", unresolvedNotes);
        writeRunLog(lb.toString(), outDir);
    }

    private void exportUnsteadyFields(File outDir, boolean meanOn, java.util.Set<String> baseline,
            Map<String, List<String>> meanAppeared, String[] meanDefs, List<String> meanSources, List<FieldFunction> meanSourceFfs, double dVal) {
        File planesDir = sessionRelativeDir(WORK_DIR + File.separator + outDir.getName() + File.separator + "planes");
        File linesDir = sessionRelativeDir(WORK_DIR + File.separator + outDir.getName() + File.separator + "lines");
        List<FieldFunction> standard = new ArrayList<FieldFunction>();
        for (int i = 0; i < PLANE_CANONICAL.length; i++) {
            standard.add(fieldFunction(PLANE_CANONICAL[i]));
        }
        for (int i = 0; i < PLANES.length; i++) {
            XyzInternalTable t = (XyzInternalTable) sim.getTableManager().hasTable("LLM_table_" + PLANES[i]);
            t.setFieldFunctions(standard);
            File f = new File(planesDir, "plane_" + PLANES[i] + "_raw.csv");
            t.extract();
            t.export(f.getAbsolutePath(), ",");
            log(f.getName() + ": " + normaliseCsv(f, PLANE_CANONICAL, PLANE_CANONICAL) + " rows");
        }
        if (!meanOn) {
            unresolved("mean fields were never started; mean planes and line not written");
            return;
        }
        // Longest-key match, so a StaticPressure mean is not taken for a Pressure mean.
        int nSrc = meanSources.size();
        String[] meanName = new String[nSrc];
        int[] count = new int[nSrc];
        boolean[] direct = new boolean[nSrc];
        java.util.Set<String> taken = new HashSet<String>();
        for (int k = 0; k < nSrc; k++) {
            List<String> appeared = meanAppeared.get(meanSources.get(k));
            if (appeared != null && appeared.size() == 1) {
                meanName[k] = appeared.get(0);
                count[k] = 1;
                direct[k] = true;
                taken.add(appeared.get(0));
            }
        }
        for (Object o : sim.getFieldFunctionManager().getObjects()) {
            String n = ((FieldFunction) o).getFunctionName();
            if (baseline.contains(n) || taken.contains(n)) {
                continue;
            }
            String nc = n.replace(" ", "");
            int best = -1;
            int bestLen = 0;
            for (int k = 0; k < nSrc; k++) {
                if (direct[k]) {
                    continue;
                }
                String pres = meanSourceFfs.get(k).getPresentationName();
                String fn = meanSourceFfs.get(k).getFunctionName();
                String[] keys = { meanSources.get(k), fn == null ? "" : fn.replace(" ", ""),
                    pres == null ? "" : pres.replace(" ", "") };
                for (int j = 0; j < keys.length; j++) {
                    if (keys[j].length() > bestLen && nc.contains(keys[j])) {
                        best = k;
                        bestLen = keys[j].length();
                    }
                }
            }
            if (best >= 0) {
                meanName[best] = n;
                count[best]++;
            }
        }
        StringBuilder found = new StringBuilder();
        boolean ok = true;
        for (int k = 0; k < nSrc; k++) {
            found.append(k == 0 ? "" : ", ").append(meanSources.get(k)).append(": ").append(count[k]);
            ok = ok && count[k] == 1;
        }
        if (!ok) {
            unresolved("mean field functions not identified (new names per source: " + found
                + "); mean planes and line not written");
            return;
        }
        StringBuilder names = new StringBuilder();
        for (int k = 0; k < nSrc; k++) {
            names.append(k == 0 ? "" : ", ").append(meanSources.get(k)).append(" -> ").append(meanName[k])
                .append(direct[k] ? " (appeared with its monitor)" : " (matched by name)");
        }
        log("mean field functions: " + names);
        List<FieldFunction> meanFfs = new ArrayList<FieldFunction>();
        for (int i = 0; i < MEAN_FF_NAMES.length; i++) {
            String def = meanDefs[i];
            for (int k = 0; k < nSrc; k++) {
                def = def.replace(meanPlaceholder(meanSources.get(k)), "{" + meanName[k] + "}");
            }
            UserFieldFunction uf = userFieldFunctionOrNull(MEAN_FF_NAMES[i]);
            if (uf == null) {
                uf = sim.getFieldFunctionManager().createFieldFunction();
                uf.setPresentationName(MEAN_FF_NAMES[i]);
                uf.setFunctionName(MEAN_FF_NAMES[i]);
                created(MEAN_FF_NAMES[i] + " (UserFieldFunction)");
            }
            uf.setDefinition(def);
            modified(MEAN_FF_NAMES[i], "Definition", "(unread)", def);
            meanFfs.add(uf);
        }
        String[] exported = { "x_D", "y_D", "z_D", MEAN_FF_NAMES[0], MEAN_FF_NAMES[1], MEAN_FF_NAMES[2], MEAN_FF_NAMES[3] };
        List<FieldFunction> meanTableFfs = new ArrayList<FieldFunction>();
        for (int i = 0; i < 3; i++) {
            meanTableFfs.add(standard.get(i));
        }
        meanTableFfs.addAll(meanFfs);
        for (int i = 0; i < PLANES.length; i++) {
            XyzInternalTable t = (XyzInternalTable) sim.getTableManager().hasTable("LLM_table_" + PLANES[i]);
            try {
                t.setFieldFunctions(meanTableFfs);
                File f = new File(planesDir, "plane_" + PLANES[i] + "_mean_raw.csv");
                t.extract();
                t.export(f.getAbsolutePath(), ",");
                log(f.getName() + ": " + normaliseCsv(f, exported, PLANE_CANONICAL) + " rows");
            } finally {
                t.setFieldFunctions(standard);
            }
        }

        LinePart lp = null;
        for (Object o : sim.getPartManager().getObjects()) {
            if (o instanceof LinePart && WAKE_LINE.equals(((LinePart) o).getPresentationName())) {
                lp = (LinePart) o;
            }
        }
        if (lp == null) {
            lp = sim.getPartManager().createLinePart();
            lp.setPresentationName(WAKE_LINE);
            created(WAKE_LINE + " (LinePart)");
            lp.getInputParts().addPart((star.base.neo.NamedObject) region("fluid"));
        }
        star.common.Units m = (star.common.Units) sim.getUnitsManager().getObject("m");
        lp.getPoint1Coordinate().setCoordinate(m, m, m, new DoubleVector(new double[] { 0.5 * dVal, 0.0, 0.0 }));
        lp.getPoint2Coordinate().setCoordinate(m, m, m, new DoubleVector(new double[] { 15.0 * dVal, 0.0, 0.0 }));
        lp.setResolution(WAKE_LINE_POINTS);
        modified(WAKE_LINE, "Points", "(unread)", "x = 0.5 D to 15 D, y = z = 0, " + WAKE_LINE_POINTS + " points");
        Object existing = sim.getTableManager().hasTable(WAKE_TABLE);
        XyzInternalTable lt;
        if (existing instanceof XyzInternalTable) {
            lt = (XyzInternalTable) existing;
        } else {
            lt = sim.getTableManager().createTabularObject(XyzInternalTable.class);
            lt.setPresentationName(WAKE_TABLE);
            created(WAKE_TABLE + " (XyzInternalTable)");
            lt.getParts().addPart(lp);
            lt.setRepresentation(sim.getRepresentationManager().getDefaultFvRepresentation());
            lt.setExtractVertexData(true);
        }
        List<FieldFunction> lineFfs = new ArrayList<FieldFunction>();
        for (int i = 0; i < 3; i++) {
            lineFfs.add(standard.get(i));
        }
        for (int i = 1; i < MEAN_FF_NAMES.length; i++) {
            lineFfs.add(meanFfs.get(i));
        }
        lt.setFieldFunctions(lineFfs);
        File lf = new File(linesDir, "line_wake_mean.csv");
        lt.extract();
        lt.export(lf.getAbsolutePath(), ",");
        String[] lineExported = { "x_D", "y_D", "z_D", MEAN_FF_NAMES[1], MEAN_FF_NAMES[2], MEAN_FF_NAMES[3] };
        String[] lineCanonical = { "x_D", "y_D", "z_D", "u_over_U", "v_over_U", "w_over_U" };
        int rows = normaliseCsv(lf, lineExported, lineCanonical);
        log(lf.getName() + ": " + rows + " rows");
        if (rows != WAKE_LINE_POINTS) {
            unresolved("line_wake_mean.csv has " + rows + " rows, expected " + WAKE_LINE_POINTS
                + " (0.5 D to 15 D every 0.05 D); the Resolution of the line part may count segments");
        }
    }

    private static String[] splitCsv(String line) {
        String[] parts = line.split(",", -1);
        for (int i = 0; i < parts.length; i++) {
            String s = parts[i].trim();
            if (s.length() >= 2 && s.startsWith("\"") && s.endsWith("\"")) {
                s = s.substring(1, s.length() - 1);
            }
            parts[i] = s;
        }
        return parts;
    }

    private static String headerName(String s) {
        int cut = s.length();
        int a = s.indexOf('(');
        int b = s.indexOf('[');
        if (a >= 0) {
            cut = Math.min(cut, a);
        }
        if (b >= 0) {
            cut = Math.min(cut, b);
        }
        return s.substring(0, cut).trim();
    }

    private List<String> readLines(File f) {
        List<String> out = new ArrayList<String>();
        BufferedReader r = null;
        try {
            r = new BufferedReader(new InputStreamReader(new FileInputStream(f), StandardCharsets.UTF_8));
            String ln;
            while ((ln = r.readLine()) != null) {
                out.add(ln);
            }
        } catch (java.io.IOException e) {
            throw new RuntimeException("run_macro: could not read " + f.getName() + ": " + e.getMessage());
        } finally {
            if (r != null) {
                try { r.close(); } catch (java.io.IOException e) { }
            }
        }
        return out;
    }

    private int normaliseCsv(File f, String[] exported, String[] canonical) {
        List<String> lines = readLines(f);
        int h = 0;
        while (h < lines.size() && lines.get(h).trim().isEmpty()) {
            h++;
        }
        if (h == lines.size()) {
            throw new RuntimeException("run_macro: " + f.getName() + " is empty.");
        }
        String[] header = splitCsv(lines.get(h));
        int[] col = new int[exported.length];
        for (int i = 0; i < exported.length; i++) {
            col[i] = -1;
            for (int j = 0; j < header.length; j++) {
                if (headerName(header[j]).equals(exported[i])) {
                    if (col[i] >= 0) {
                        throw new RuntimeException("run_macro: column '" + exported[i] + "' appears twice in "
                            + f.getName() + ": " + lines.get(h));
                    }
                    col[i] = j;
                }
            }
            if (col[i] < 0) {
                throw new RuntimeException("run_macro: column '" + exported[i] + "' not found in "
                    + f.getName() + ": " + lines.get(h));
            }
        }
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < canonical.length; i++) {
            sb.append(i == 0 ? "" : ",").append(canonical[i]);
        }
        sb.append('\n');
        int rows = 0;
        for (int r = h + 1; r < lines.size(); r++) {
            if (lines.get(r).trim().isEmpty()) {
                continue;
            }
            String[] fld = splitCsv(lines.get(r));
            if (fld.length != header.length) {
                throw new RuntimeException("run_macro: " + f.getName() + " row " + (r + 1) + " has "
                    + fld.length + " fields, header has " + header.length + ".");
            }
            for (int i = 0; i < col.length; i++) {
                sb.append(i == 0 ? "" : ",").append(fld[col[i]]);
            }
            sb.append('\n');
            rows++;
        }
        writeTextFile(f, sb.toString());
        return rows;
    }

    private void saveUnderOwnName(String path) {
        try {
            sim.saveState(path);
            log("simulation saved under its own name");
        } catch (Exception e) {
            unresolved("save under own name failed after the run-mode stop (" + e.getMessage()
                + "); " + path + " does not hold the final state of this run");
            log("WARNING: simulation NOT saved under its own name: " + e.getMessage());
        }
    }

    private static final class WindowStats {
        final double mean;
        final double sd;
        final int nCycles;

        WindowStats(double mean, double sd, int nCycles) {
            this.mean = mean;
            this.sd = sd;
            this.nCycles = nCycles;
        }
    }

    private static final class ConvergenceState {
        String status = null;
        String stopReason = null;
        int iterations = 0;
        int windowsClosed = 0;
        final List<List<WindowStats>> windows = new ArrayList<List<WindowStats>>();
        final List<List<Double>> pooled = new ArrayList<List<Double>>();
        final List<Double> last = new ArrayList<Double>();
        final double[] driftLast = new double[4];
        final double[] driftOverSe = new double[4];
        final double[] sdLogRatioOverTol = new double[4];
        final boolean[] pass = new boolean[4];
        final double[] published = new double[4];
        final double[] publishedSd = new double[4];
        String publishedStatistic = "instantaneous";
        int publishedWindowIterations = 1;
        int publishedNWindows = 0;
        int samplesPerWindow = 0;
        final Map<String, List<Double>> extraPooled = new LinkedHashMap<String, List<Double>>();
    }

    private void disableInheritedAsymptoticCriteria() {
        String[] names = { "cd_asymptotic", "cl_asymptotic" };
        for (int i = 0; i < names.length; i++) {
            SolverStoppingCriterion c = sim.getSolverStoppingCriterionManager().hasSolverStoppingCriterion(names[i]);
            if (c == null) {
                log("inherited stopping criterion " + names[i] + " not present; nothing to disable");
                continue;
            }
            boolean was = c.getIsUsed();
            if (was) {
                c.setIsUsed(false);
            }
            modified(names[i], "Enabled", String.valueOf(was), "false");
            log("inherited stopping criterion " + names[i] + " disabled (was in use: " + was
                + "); the window-stationarity criterion of this macro is the only stop decision in run mode");
        }
    }

    private void disableStopFileCriteria() {
        Collection<SolverStoppingCriterion> all = sim.getSolverStoppingCriterionManager().getObjects();
        int seen = 0;
        for (SolverStoppingCriterion c : all) {
            if (!(c instanceof AbortFileStoppingCriterion)) {
                continue;
            }
            seen++;
            String name = c.getPresentationName();
            boolean was = c.getIsUsed();
            if (was) {
                c.setIsUsed(false);
            }
            modified(name, "Enabled", String.valueOf(was), "false");
            log("stopping criterion " + name + " (Stop File) disabled (was in use: " + was
                + "); the window-stationarity criterion of this macro is the only stop decision in run mode");
        }
        if (seen == 0) {
            log("stopping criterion Stop File not present; nothing to disable");
        }
    }

    private void ensureStepCeiling() {
        Object maxSteps = sim.getSolverStoppingCriterionManager().hasObject("Maximum Steps");
        if (!(maxSteps instanceof StepStoppingCriterion)) {
            throw new RuntimeException("run_macro: stopping criterion 'Maximum Steps' is "
                + (maxSteps == null ? "missing" : "a " + maxSteps.getClass().getSimpleName())
                + ", not a StepStoppingCriterion; the step ceiling cannot be checked.");
        }
        StepStoppingCriterion steps = (StepStoppingCriterion) maxSteps;
        int was = steps.getMaximumNumberSteps();
        if (was < MAX_ITERATIONS) {
            steps.setMaximumNumberSteps(MAX_ITERATIONS);
            modified("Maximum Steps", "Maximum Steps", String.valueOf(was), String.valueOf(MAX_ITERATIONS));
            log("step ceiling raised for this session from " + was + " to " + MAX_ITERATIONS
                + ": Maximum Steps would have stopped the solver before MAX_ITERATIONS");
        } else {
            log("step ceiling Maximum Steps=" + was + " left alone (not below " + MAX_ITERATIONS + ")");
        }
    }

    private String noSteadyStateReason(ConvergenceState st, int q, int k, int endK) {
        WindowStats a = st.windows.get(q).get(k - 2);
        WindowStats b = st.windows.get(q).get(k - 1);
        int n = Math.min(a.nCycles, b.nCycles);
        String clause;
        if (n < MIN_CYCLES) {
            clause = "cycles in the two windows " + a.nCycles + " and " + b.nCycles + ", n = the smaller = "
                + n + " < " + MIN_CYCLES;
        } else if (!(st.driftOverSe[q] <= K_GATE)) {
            clause = "drift/SE = " + st.driftOverSe[q] + " > " + K_GATE;
        } else {
            double logRatio = (a.sd > 0.0 && b.sd > 0.0) ? Math.abs(Math.log(b.sd / a.sd)) : Double.POSITIVE_INFINITY;
            clause = "sd log ratio = " + logRatio + " over tolerance";
        }
        return "Reached " + MAX_ITERATIONS + " iterations; " + QUANTITIES[q] + " failed the stationarity gate in windows "
            + (endK - 2 * WINDOW_ITERATIONS) + "-" + (endK - WINDOW_ITERATIONS) + " and "
            + (endK - WINDOW_ITERATIONS) + "-" + endK + " (" + clause + ").";
    }

    private void closeWindow(ConvergenceState st, List<List<Double>> buffer, int windowSamples) {
        for (int q = 0; q < QUANTITIES.length; q++) {
            List<Double> w = buffer.get(q);
            if (w.size() != windowSamples) {
                throw new RuntimeException("run_macro: closed window " + (st.windowsClosed + 1) + " of "
                    + QUANTITIES[q] + " holds " + w.size() + " samples, expected exactly " + windowSamples + ".");
            }
            double m = meanOf(w);
            double s = sdOf(w, m);
            int crossings = crossings(w, m, HYSTERESIS_SD * s);
            int nCycles = crossings / 2;
            st.windows.get(q).add(new WindowStats(m, s, nCycles));
            st.pooled.get(q).addAll(w);
            w.clear();
        }
        st.windowsClosed++;
        st.samplesPerWindow = windowSamples;
        StringBuilder sb = new StringBuilder();
        sb.append("window ").append(st.windowsClosed).append(" closed at iteration ")
          .append(DISCARD_ITERATIONS + st.windowsClosed * WINDOW_ITERATIONS)
          .append(" with ").append(windowSamples).append(" samples per quantity:");
        for (int q = 0; q < QUANTITIES.length; q++) {
            WindowStats ws = st.windows.get(q).get(st.windowsClosed - 1);
            sb.append(' ').append(QUANTITIES[q]).append("(m=").append(ws.mean).append(" s=").append(ws.sd)
              .append(" n_cycles=").append(ws.nCycles).append(')');
        }
        log(sb.toString());
    }

    private void gateQuantity(ConvergenceState st, int q, int k) {
        WindowStats a = st.windows.get(q).get(k - 2);
        WindowStats b = st.windows.get(q).get(k - 1);
        int n = Math.min(a.nCycles, b.nCycles);
        double drift = b.mean - a.mean;
        st.driftLast[q] = drift;
        if (n < MIN_CYCLES) {
            st.driftOverSe[q] = Double.NaN;
            st.sdLogRatioOverTol[q] = Double.NaN;
            st.pass[q] = false;
            return;
        }
        double se = Math.sqrt((a.sd * a.sd + b.sd * b.sd) / n);
        double driftOverSe = se > 0.0 ? Math.abs(drift) / se : (drift == 0.0 ? 0.0 : Double.POSITIVE_INFINITY);
        double tol = K_SD / Math.sqrt(n);
        double logRatio = (a.sd > 0.0 && b.sd > 0.0) ? Math.abs(Math.log(b.sd / a.sd)) : Double.POSITIVE_INFINITY;
        st.driftOverSe[q] = driftOverSe;
        st.sdLogRatioOverTol[q] = logRatio / tol;
        st.pass[q] = driftOverSe <= K_GATE && logRatio <= tol;
    }

    private void publish(ConvergenceState st) {
        boolean pooledPath = ("stationary".equals(st.status) || "no_steady_state".equals(st.status))
            && st.windowsClosed > 0;
        if (pooledPath) {
            for (int q = 0; q < QUANTITIES.length; q++) {
                List<Double> p = st.pooled.get(q);
                double m = meanOf(p);
                st.published[q] = m;
                st.publishedSd[q] = sdOf(p, m);
            }
            st.publishedStatistic = "iteration_mean";
            st.publishedWindowIterations = st.windowsClosed * WINDOW_ITERATIONS;
            st.publishedNWindows = st.windowsClosed;
        } else {
            for (int q = 0; q < QUANTITIES.length; q++) {
                st.published[q] = st.last.get(q).doubleValue();
                st.publishedSd[q] = 0.0;
            }
            st.publishedStatistic = "instantaneous";
            st.publishedWindowIterations = 1;
            st.publishedNWindows = "converged".equals(st.status) ? 1 : 0;
        }
        log("published statistic=" + st.publishedStatistic
            + " window_iterations=" + st.publishedWindowIterations
            + " n_windows=" + st.publishedNWindows);
    }

    private static double meanOf(List<Double> xs) {
        if (xs.isEmpty()) {
            return Double.NaN;
        }
        double sum = 0.0;
        for (int i = 0; i < xs.size(); i++) {
            sum += xs.get(i).doubleValue();
        }
        return sum / xs.size();
    }

    // Computed from the array, not from the solver's Variance statistic, whose divisor is unchecked.
    private static double sdOf(List<Double> xs, double m) {
        int n = xs.size();
        if (n < 2) {
            return Double.NaN;
        }
        double sq = 0.0;
        for (int i = 0; i < n; i++) {
            double d = xs.get(i).doubleValue() - m;
            sq += d * d;
        }
        return Math.sqrt(sq / (n - 1));
    }

    private static double minOf(List<Double> xs) {
        if (xs.isEmpty()) {
            return Double.NaN;
        }
        double m = xs.get(0).doubleValue();
        for (int i = 1; i < xs.size(); i++) {
            double v = xs.get(i).doubleValue();
            if (v < m) {
                m = v;
            }
        }
        return m;
    }

    private static double maxOf(List<Double> xs) {
        if (xs.isEmpty()) {
            return Double.NaN;
        }
        double m = xs.get(0).doubleValue();
        for (int i = 1; i < xs.size(); i++) {
            double v = xs.get(i).doubleValue();
            if (v > m) {
                m = v;
            }
        }
        return m;
    }

    private static int crossings(List<Double> xs, double m, double band) {
        double hi = m + band;
        double lo = m - band;
        int state = 0;
        int count = 0;
        for (int i = 0; i < xs.size(); i++) {
            double v = xs.get(i).doubleValue();
            if (v > hi) {
                if (state == -1) {
                    count++;
                }
                state = 1;
            } else if (v < lo) {
                if (state == 1) {
                    count++;
                }
                state = -1;
            }
        }
        return count;
    }

    private static final class Declarations {
        int[] designedRange;
        String regime;
        String regimeRef;
        List<String> uncertaintyKeys = new ArrayList<String>();
        List<String> uncertaintyValues = new ArrayList<String>();
    }

    private Declarations readDeclarations(Properties p) {
        Declarations d = new Declarations();
        if (p.getProperty("designed_for_re_range") != null) {
            String v = requireProperty(p, "designed_for_re_range");
            String[] parts = v.split(",", -1);
            if (parts.length != 2) {
                throw new RuntimeException("run_macro: property 'designed_for_re_range' must be '<min>,<max>', got '" + v + "'.");
            }
            d.designedRange = new int[2];
            for (int i = 0; i < 2; i++) {
                try {
                    d.designedRange[i] = Integer.parseInt(parts[i].trim());
                } catch (NumberFormatException e) {
                    throw new RuntimeException("run_macro: property 'designed_for_re_range' is not two integers: '" + v + "'.");
                }
            }
        }
        if (p.getProperty("regime_expected") != null) {
            d.regime = requireProperty(p, "regime_expected");
            d.regimeRef = requireProperty(p, "regime_ref");
        } else if (p.getProperty("regime_ref") != null) {
            throw new RuntimeException("run_macro: property 'regime_ref' without 'regime_expected'.");
        }
        if (p.getProperty("uncertainty_keys") != null) {
            String[] keys = requireProperty(p, "uncertainty_keys").split(",", -1);
            for (int i = 0; i < keys.length; i++) {
                String k = keys[i].trim();
                if (k.length() == 0) {
                    throw new RuntimeException("run_macro: property 'uncertainty_keys' has an empty key.");
                }
                d.uncertaintyKeys.add(k);
                d.uncertaintyValues.add(requireProperty(p, "uncertainty." + k));
            }
        }
        log("declared designed_for_re_range=" + (d.designedRange == null ? "none" : d.designedRange[0] + "," + d.designedRange[1])
            + " regime_expected=" + (d.regime == null ? "none" : d.regime)
            + " uncertainty=" + (d.uncertaintyKeys.isEmpty() ? "none" : d.uncertaintyKeys.toString()));
        return d;
    }

    private static String four(int n) {
        String s = Integer.toString(n);
        while (s.length() < 4) {
            s = "0" + s;
        }
        return s;
    }

    private void checkInheritedObjects() {
        for (int i = 0; i < INHERITED_PARAMETERS.length; i++) {
            parameter(INHERITED_PARAMETERS[i]);
            precondition("parameter " + INHERITED_PARAMETERS[i]);
        }
        // ContinuumManager.getObject may throw or return null on a missing name; both count as absent.
        Object continuum;
        try {
            continuum = sim.getContinuumManager().getObject("fluid_physics");
        } catch (RuntimeException e) {
            continuum = null;
        }
        if (continuum == null) {
            sim.println("run_macro: missing physics continuum: fluid_physics");
            throw new RuntimeException("run_macro: missing physics continuum 'fluid_physics'.");
        }
        precondition("physics continuum fluid_physics");

        Region fluid = region("fluid");
        precondition("region fluid");
        for (int i = 0; i < WALL_BOUNDARIES.length; i++) {
            boundary(fluid, WALL_BOUNDARIES[i]);
            precondition("wall boundary " + WALL_BOUNDARIES[i]);
        }
        for (int i = 0; i < NONWALL_BOUNDARIES.length; i++) {
            boundary(fluid, NONWALL_BOUNDARIES[i]);
            precondition("non-wall boundary " + NONWALL_BOUNDARIES[i]);
        }

        AutoMeshOperation mesh = meshCube();
        precondition("mesh operation mesh_cube");
        String[] inheritedControls = { "cube_refinement", "wake_refinement" };
        for (int i = 0; i < inheritedControls.length; i++) {
            if (mesh.getCustomMeshControls().hasObject(inheritedControls[i]) == null) {
                sim.println("run_macro: missing custom mesh control: " + inheritedControls[i]);
                throw new RuntimeException("run_macro: missing custom mesh control '" + inheritedControls[i] + "'.");
            }
            precondition("custom mesh control " + inheritedControls[i]);
        }

        requireRenamedFieldFunctions();
        for (int i = 0; i < INHERITED_FIELD_FUNCTIONS.length; i++) {
            fieldFunction(INHERITED_FIELD_FUNCTIONS[i]);
            precondition("field function " + INHERITED_FIELD_FUNCTIONS[i]);
        }
        for (int i = 0; i < INHERITED_PARTS.length; i++) {
            derivedPart(INHERITED_PARTS[i]);
            precondition("derived part " + INHERITED_PARTS[i]);
        }
        for (int i = 0; i < INHERITED_REPORTS.length; i++) {
            report(INHERITED_REPORTS[i]);
            precondition("report " + INHERITED_REPORTS[i]);
        }
        for (int i = 0; i < INHERITED_MONITORS.length; i++) {
            monitor(INHERITED_MONITORS[i]);
            precondition("monitor " + INHERITED_MONITORS[i]);
        }
        for (int i = 0; i < INHERITED_CRITERIA.length; i++) {
            if (sim.getSolverStoppingCriterionManager().hasObject(INHERITED_CRITERIA[i]) == null) {
                sim.println("run_macro: missing stopping criterion: " + INHERITED_CRITERIA[i]);
                throw new RuntimeException("run_macro: missing stopping criterion '" + INHERITED_CRITERIA[i] + "'.");
            }
            precondition("stopping criterion " + INHERITED_CRITERIA[i]);
        }
    }

    private void checkOwnedObjects() {
        int firstCheck = preconditionsChecked.size();
        AutoMeshOperation mesh = meshCube();
        if (mesh.getCustomMeshControls().hasObject("LLM_prism_off_nonwall") == null) {
            sim.println("run_macro: missing owned object: LLM_prism_off_nonwall");
            throw new RuntimeException("run_macro: missing owned object 'LLM_prism_off_nonwall'.");
        }
        precondition("owned LLM_prism_off_nonwall");

        if (sim.getPartManager().hasObject("LLM_probe_axis_x2D") == null) {
            sim.println("run_macro: missing owned object: LLM_probe_axis_x2D");
            throw new RuntimeException("run_macro: missing owned object 'LLM_probe_axis_x2D'.");
        }
        precondition("owned LLM_probe_axis_x2D");

        List<String> ownedReports = new ArrayList<String>();
        ownedReports.add("LLM_u_over_U_axis_x2D");
        ownedReports.add("LLM_cell_count");
        for (int f = 0; f < FIELDS.length; f++) {
            for (int e = 0; e < EXTREMA.length; e++) {
                for (int p = 0; p < PLANES.length; p++) {
                    ownedReports.add("LLM_" + FIELDS[f] + "_" + EXTREMA[e] + "_" + PLANES[p]);
                }
            }
        }
        for (int i = 0; i < ownedReports.size(); i++) {
            report(ownedReports.get(i));
            precondition("owned report " + ownedReports.get(i));
        }

        for (int p = 0; p < PLANES.length; p++) {
            String t = "LLM_table_" + PLANES[p];
            if (sim.getTableManager().hasTable(t) == null) {
                sim.println("run_macro: missing owned object: " + t);
                throw new RuntimeException("run_macro: missing owned object '" + t + "'.");
            }
            precondition("owned table " + t);
        }

        Scene plane = sim.getSceneManager().hasScene(PLANE_SCENE);
        if (plane == null) {
            sim.println("run_macro: missing owned object: " + PLANE_SCENE);
            throw new RuntimeException("run_macro: missing owned object '" + PLANE_SCENE + "'.");
        }
        precondition("owned scene " + PLANE_SCENE);
        String[] planeDisplayers = { PLANE_DISP, PLANE_BODY };
        for (int i = 0; i < planeDisplayers.length; i++) {
            if (!plane.getDisplayerManager().hasDisplayer(planeDisplayers[i])) {
                sim.println("run_macro: missing owned object: " + planeDisplayers[i]);
                throw new RuntimeException("run_macro: missing owned object '" + planeDisplayers[i] + "'.");
            }
            precondition("owned displayer " + planeDisplayers[i]);
        }
        if (sim.getAnnotationManager().hasObject(PLANE_TITLE) == null) {
            sim.println("run_macro: missing owned object: " + PLANE_TITLE);
            throw new RuntimeException("run_macro: missing owned object '" + PLANE_TITLE + "'.");
        }
        precondition("owned annotation " + PLANE_TITLE);
        int owned = 0;
        for (int i = firstCheck; i < preconditionsChecked.size(); i++) {
            if (preconditionsChecked.get(i).startsWith("owned ")) {
                owned++;
            }
        }
        if (owned != OWNED_OBJECTS_EXPECTED) {
            throw new RuntimeException("run_macro: closed list checked " + owned + " owned objects, expected "
                + OWNED_OBJECTS_EXPECTED + ".");
        }
        precondition("closed list of " + OWNED_OBJECTS_EXPECTED + " owned objects");
    }

    private void appendSummaryHead(StringBuilder sb, int reTarget, Declarations decl, double d, double u,
            double rho, double mu, long cells, double[][] domainExtent, Double baseSizeOverD) {
        sb.append("  \"frame\": {\n");
        sb.append("    \"x\": \"streamwise, from inlet to outlet\",\n");
        sb.append("    \"y\": \"normal to lateral_yminus/lateral_yplus\",\n");
        sb.append("    \"z\": \"normal to lateral_zminus/lateral_zplus\",\n");
        sb.append("    \"handedness\": \"right\"\n");
        sb.append("  },\n");

        sb.append("  \"reference\": {\n");
        sb.append("    \"side_m\": ").append(num(d)).append(",\n");
        sb.append("    \"velocity_m_per_s\":").append(num(u)).append(",\n");
        sb.append("    \"density_kg_per_m3\":").append(num(rho)).append(",\n");
        sb.append("    \"dynamic_viscosity_pa_s\": ").append(num(mu)).append(",\n");
        sb.append("    \"note\": \"Only dimensional block in this file. ")
          .append("All other scalars are nondimensional groups.\"\n");
        sb.append("  },\n");

        sb.append(environmentBlock()).append(",\n");

        sb.append("  \"sweep\": {\n");
        sb.append("    \"parameter\": \"Re\",\n");
        sb.append("    \"value\": ").append(reTarget).append("\n");
        sb.append("  },\n");

        sb.append("  \"mesh\": {\n");
        sb.append("    \"cells\": ").append(cells).append(",\n");
        sb.append("    \"identical_across_sweep\": true,\n");
        if (decl.designedRange == null) {
            sb.append("    \"designed_for_Re_range\": null,\n");
        } else {
            sb.append("    \"designed_for_Re_range\": [").append(decl.designedRange[0]).append(", ")
              .append(decl.designedRange[1]).append("],\n");
        }
        sb.append("    \"prism_layers_wall\": ").append(PRISM_LAYERS_DEFAULT).append(",\n");
        sb.append("    \"prism_stretching\": ").append(num(PRISM_STRETCHING_DEFAULT)).append(",\n");
        sb.append("    \"prism_layers_nonwall\": ").append(PRISM_LAYERS_NONWALL).append(",\n");
        sb.append("    \"wake_cell_size_D\": ")
          .append(baseSizeOverD == null ? "null" : num(WAKE_OVER_BASE * baseSizeOverD.doubleValue()))
          .append(",\n");
        sb.append("    \"note\": \"declared range; no y+ or mesh-independence study\"\n");
        sb.append("  },\n");

        if (domainExtent != null) {
            sb.append("  \"domain\": {\n");
            for (int a = 0; a < DOMAIN_AXES.length; a++) {
                sb.append("    \"").append(DOMAIN_AXES[a]).append("_D\": [").append(num(domainExtent[a][0]))
                  .append(", ").append(num(domainExtent[a][1])).append("]")
                  .append(a < DOMAIN_AXES.length - 1 ? ",\n" : "\n");
            }
            sb.append("  },\n");
        }
    }

    private String buildSummaryJson(int reTarget, Declarations decl, double d, double u, double rho, double mu,
            long cells, double[][] domainExtent, ConvergenceState st, Double baseSizeOverD) {
        StringBuilder sb = new StringBuilder();
        sb.append("{\n");

        appendSummaryHead(sb, reTarget, decl, d, u, rho, mu, cells, domainExtent, baseSizeOverD);

        String regime = decl.regime;
        String mismatch = regime == null ? "null"
            : String.valueOf("converged".equals(st.status) && !"steady".equals(regime));
        sb.append("  \"convergence\": {\n");
        sb.append("    \"solver\": \"steady segregated\",\n");
        sb.append("    \"criterion\": \"window_stationarity\",\n");
        sb.append("    \"criterion_version\": 2,\n");
        sb.append("    \"time_basis\": \"solver iterations (pseudo-time); iteration means are not ")
          .append("physical time averages\",\n");
        if (regime == null) {
            sb.append("    \"regime_expected\": {\"value\": null, \"source\": \"not declared\"},\n");
        } else {
            sb.append("    \"regime_expected\": {\"value\": ").append(str(regime))
              .append(", \"source\": \"declared\", \"ref\": ").append(str(decl.regimeRef)).append("},\n");
        }
        sb.append("    \"status\": ").append(str(st.status)).append(",\n");
        sb.append("    \"stop_reason\": ").append(str(st.stopReason)).append(",\n");
        boolean gateEvaluated = "stationary".equals(st.status) || "no_steady_state".equals(st.status);
        sb.append("    \"stationarity_test_evaluated\": ").append(gateEvaluated).append(",\n");
        if (!gateEvaluated) {
            String why = "converged".equals(st.status)
                ? "the run stopped on the steady floor of a closed window, before the test between two "
                    + "windows was evaluated; pass, drift_over_se and sd_log_ratio_over_tol are null"
                : "the run stopped before the test between two windows was evaluated; pass, drift_over_se "
                    + "and sd_log_ratio_over_tol are null";
            sb.append("    \"stationarity_test_note\": ").append(str(why)).append(",\n");
        }
        sb.append("    \"solver_regime_mismatch\": ").append(mismatch).append(",\n");
        sb.append("    \"iterations\": ").append(st.iterations).append(",\n");
        sb.append("    \"discard_iterations\": ").append(DISCARD_ITERATIONS).append(",\n");
        sb.append("    \"window_iterations\": ").append(WINDOW_ITERATIONS).append(",\n");
        sb.append("    \"windows_closed\": ").append(st.windowsClosed).append(",\n");
        sb.append("    \"sampling_interval\": ").append(SAMPLING_INTERVAL).append(",\n");
        sb.append("    \"max_iterations\": ").append(MAX_ITERATIONS).append(",\n");
        sb.append("    \"k_gate\": ").append(num(K_GATE)).append(",\n");
        sb.append("    \"k_sd\": ").append(num(K_SD)).append(",\n");
        sb.append("    \"min_cycles\": ").append(MIN_CYCLES).append(",\n");
        if (!decl.uncertaintyKeys.isEmpty()) {
            sb.append("    \"uncertainty\": {\n");
            for (int i = 0; i < decl.uncertaintyKeys.size(); i++) {
                sb.append("      ").append(str(decl.uncertaintyKeys.get(i))).append(": ")
                  .append(decl.uncertaintyValues.get(i))
                  .append(i + 1 < decl.uncertaintyKeys.size() ? ",\n" : "\n");
            }
            sb.append("    },\n");
        }
        sb.append("    \"quantities\": {\n");
        for (int q = 0; q < QUANTITIES.length; q++) {
            List<WindowStats> ws = st.windows.get(q);
            WindowStats lastW = ws.isEmpty() ? null : ws.get(ws.size() - 1);
            sb.append("      \"").append(QUANTITIES[q]).append("\": {\"window_means\": [");
            for (int w = 0; w < ws.size(); w++) {
                sb.append(w == 0 ? "" : ", ").append(num(ws.get(w).mean));
            }
            sb.append("], \"window_sds\": [");
            for (int w = 0; w < ws.size(); w++) {
                sb.append(w == 0 ? "" : ", ").append(num(ws.get(w).sd));
            }
            sb.append("],\n");
            sb.append("             \"n_cycles_last\": ").append(lastW == null ? 0 : lastW.nCycles).append(",\n");
            sb.append("             \"drift_last\": ").append(gateEvaluated ? num(st.driftLast[q]) : "null")
              .append(", \"drift_over_se\": ").append(gateEvaluated ? num(st.driftOverSe[q]) : "null")
              .append(", \"sd_log_ratio_over_tol\": ")
              .append(gateEvaluated ? num(st.sdLogRatioOverTol[q]) : "null")
              .append(", \"pass\": ").append(gateEvaluated ? String.valueOf(st.pass[q]) : "null").append("}");
            sb.append(q == QUANTITIES.length - 1 ? "\n" : ",\n");
        }
        sb.append("    }\n");
        sb.append("  },\n");

        sb.append("  \"forces\": {\n");
        appendPublished(sb, st, 0, false);
        appendExtraMeanPublished(sb, st, "cd_pressure", "cd_pressure", false);
        appendExtraMeanPublished(sb, st, "cd_friction", "cd_friction", false);
        appendPublished(sb, st, 1, false);
        appendPublished(sb, st, 2, true);
        sb.append("  },\n");

        sb.append("  \"pressure\": {\n");
        appendPublished(sb, st, 3, false);
        appendExtraExtremumPublished(sb, st, "cp_min", "cp_min", "min", false);
        appendExtraExtremumPublished(sb, st, "cp_stagnation", "cp_stagnation", "max", true);
        sb.append("  },\n");

        sb.append("  \"wake\": {\n");
        appendExtraMeanPublished(sb, st, "x_reattach", "x_reattach_D", false);
        appendExtraMeanPublished(sb, st, "recirculation_length_D", "recirculation_length_D", false);
        sb.append("    \"note\": \"mean of instantaneous lengths; not the recirculation length of the ")
          .append("time-averaged field, which is out of scope for this part; both lengths are cell ")
          .append("centroids, so they are resolved only to mesh.wake_cell_size_D, the wake trimmer size\"\n");
        sb.append("  },\n");

        double massFlowScale = rho * u * d * d;
        sb.append("  \"mass\": {\n");
        appendExtraMeanPublished(sb, st, "mdot_in", "mdot_in_over_rhoUD2", massFlowScale, false);
        appendExtraMeanPublished(sb, st, "mdot_out", "mdot_out_over_rhoUD2", massFlowScale, false);
        appendExtraMeanPublished(sb, st, "mass_imbalance", "mass_imbalance", true);
        sb.append("  },\n");

        sb.append("  \"probes\": {\n");
        sb.append("    \"LLM_u_over_U_axis_x2D\": {\n");
        sb.append("      \"value\": ")
          .append(num(extraPublishedValue(st, "LLM_u_over_U_axis_x2D", "mean"))).append(",\n");
        sb.append("      \"sd\": ").append(num(extraPublishedSd(st, "LLM_u_over_U_axis_x2D"))).append(",\n");
        sb.append("      \"window_iterations\": ").append(st.publishedWindowIterations).append(",\n");
        sb.append("      \"n_windows\": ").append(st.publishedNWindows).append(",\n");
        sb.append("      \"statistic\": ").append(str(extraStatistic(st, "mean"))).append(",\n");
        sb.append("      \"position_D\": [2.0, 0.0, 0.0],\n");
        sb.append("      \"report\": \"LLM_u_over_U_axis_x2D\"\n");
        sb.append("    }\n");
        sb.append("  },\n");

        sb.append("  \"plane_extremes\": {\n");
        sb.append("    \"note\": \"extremes of the reports on the sections (cell values), with the statistic ")
          .append("declared below; the plane CSV files hold grid nodes, so their extremes differ\",\n");
        for (int p = 0; p < PLANES.length; p++) {
            String plane = PLANES[p];
            sb.append("    \"").append(plane).append("\": {\n");
            for (int f = 0; f < FIELDS.length; f++) {
                String field = FIELDS[f];
                double lo = extraPublishedValue(st, planeExtremeReportName(field, plane, "min"), "min");
                double hi = extraPublishedValue(st, planeExtremeReportName(field, plane, "max"), "max");
                sb.append("      \"").append(field).append("\": [")
                  .append(num(lo)).append(", ").append(num(hi)).append("]");
                sb.append(f == FIELDS.length - 1 ? "\n" : ",\n");
            }
            sb.append("    },\n");
        }
        sb.append("    \"statistic\": ").append(str(extraStatistic(st, "minmax"))).append(",\n");
        sb.append("    \"window_iterations\": ").append(st.publishedWindowIterations).append(",\n");
        sb.append("    \"n_windows\": ").append(st.publishedNWindows).append("\n");
        sb.append("  }\n");

        sb.append("}\n");
        return sb.toString();
    }

    private static void appendPublished(StringBuilder sb, ConvergenceState st, int q, boolean last) {
        String n = QUANTITIES[q];
        sb.append("    \"").append(n).append("\": ").append(num(st.published[q])).append(",\n");
        sb.append("    \"").append(n).append("_sd\": ").append(num(st.publishedSd[q])).append(",\n");
        sb.append("    \"").append(n).append("_window_iterations\": ")
          .append(st.publishedWindowIterations).append(",\n");
        sb.append("    \"").append(n).append("_n_windows\": ").append(st.publishedNWindows).append(",\n");
        sb.append("    \"").append(n).append("_statistic\": ").append(str(st.publishedStatistic))
          .append(last ? "\n" : ",\n");
    }

    private double extraPublishedValue(ConvergenceState st, String reportName, String kind) {
        if (!"iteration_mean".equals(st.publishedStatistic)) {
            return value(reportName);
        }
        List<Double> xs = st.extraPooled.get(reportName);
        if ("min".equals(kind)) {
            return minOf(xs);
        }
        if ("max".equals(kind)) {
            return maxOf(xs);
        }
        return meanOf(xs);
    }

    private double extraPublishedSd(ConvergenceState st, String reportName) {
        if (!"iteration_mean".equals(st.publishedStatistic)) {
            return 0.0;
        }
        List<Double> xs = st.extraPooled.get(reportName);
        return sdOf(xs, meanOf(xs));
    }

    private static String extraStatistic(ConvergenceState st, String kind) {
        if (!"iteration_mean".equals(st.publishedStatistic)) {
            return "instantaneous";
        }
        if ("min".equals(kind)) {
            return "window_min";
        }
        if ("max".equals(kind)) {
            return "window_max";
        }
        if ("minmax".equals(kind)) {
            return "window_min_max";
        }
        return "iteration_mean";
    }

    private void appendExtraMeanPublished(StringBuilder sb, ConvergenceState st, String reportName,
                                          String jsonKey, boolean last) {
        appendExtraMeanPublished(sb, st, reportName, jsonKey, 1.0, last);
    }

    private void appendExtraMeanPublished(StringBuilder sb, ConvergenceState st, String reportName,
                                          String jsonKey, double scale, boolean last) {
        sb.append("    \"").append(jsonKey).append("\": ")
          .append(num(extraPublishedValue(st, reportName, "mean") / scale)).append(",\n");
        sb.append("    \"").append(jsonKey).append("_sd\": ")
          .append(num(extraPublishedSd(st, reportName) / scale)).append(",\n");
        sb.append("    \"").append(jsonKey).append("_window_iterations\": ")
          .append(st.publishedWindowIterations).append(",\n");
        sb.append("    \"").append(jsonKey).append("_n_windows\": ").append(st.publishedNWindows).append(",\n");
        sb.append("    \"").append(jsonKey).append("_statistic\": ").append(str(extraStatistic(st, "mean")))
          .append(last ? "\n" : ",\n");
    }

    private void appendExtraExtremumPublished(StringBuilder sb, ConvergenceState st, String reportName,
                                              String jsonKey, String kind, boolean last) {
        sb.append("    \"").append(jsonKey).append("\": ")
          .append(num(extraPublishedValue(st, reportName, kind))).append(",\n");
        sb.append("    \"").append(jsonKey).append("_window_iterations\": ")
          .append(st.publishedWindowIterations).append(",\n");
        sb.append("    \"").append(jsonKey).append("_n_windows\": ").append(st.publishedNWindows).append(",\n");
        sb.append("    \"").append(jsonKey).append("_statistic\": ").append(str(extraStatistic(st, kind)))
          .append(last ? "\n" : ",\n");
    }

    // Min/Max on a region takes cell centroids, on a boundary face centroids.
    private void probeGeometry(Properties props, Region fluid) {
        List<String> targets = new ArrayList<String>();
        List<Object> parts = new ArrayList<Object>();
        for (int b = 0; b < NONWALL_BOUNDARIES.length; b++) {
            targets.add(NONWALL_BOUNDARIES[b]);
            parts.add(boundary(fluid, NONWALL_BOUNDARIES[b]));
        }
        for (int f = 0; f < WALL_BOUNDARIES.length; f++) {
            targets.add(WALL_BOUNDARIES[f]);
            parts.add(boundary(fluid, WALL_BOUNDARIES[f]));
        }
        double[][][] ext = new double[targets.size()][DOMAIN_AXES.length][2];
        List<Report> temps = new ArrayList<Report>();
        RuntimeException failure = null;
        try {
            for (int t = 0; t < targets.size(); t++) {
                for (int a = 0; a < DOMAIN_AXES.length; a++) {
                    FieldFunction pos = fieldFunction(DOMAIN_AXES[a] + "_D");
                    for (int m = 0; m < 2; m++) {
                        String name = TMP_PREFIX + targets.get(t) + "_" + DOMAIN_AXES[a] + "_D_" + (m == 1 ? "max" : "min");
                        if (reportExists(name)) {
                            throw new RuntimeException("run_macro: temporary report '" + name
                                + "' already in the simulation before it was created.");
                        }
                        ScalarReport rep = m == 1
                            ? sim.getReportManager().createReport(MaxReport.class)
                            : sim.getReportManager().createReport(MinReport.class);
                        temps.add(rep);
                        rep.setPresentationName(name);
                        rep.setFieldFunction(pos);
                        addPartToReport(name, (AnalysisReport) rep, parts.get(t));
                        double v = rep.monitoredValue();
                        if (Double.isNaN(v) || Double.isInfinite(v)) {
                            throw new RuntimeException("run_macro: temporary report '" + name + "' returned " + v + ".");
                        }
                        ext[t][a][m] = v;
                    }
                }
            }
        } catch (RuntimeException e) {
            failure = e;
        } finally {
            removeTemporaryReports(temps);
        }
        if (failure != null) {
            throw failure;
        }

        double[][] domain = new double[DOMAIN_AXES.length][2];
        for (int a = 0; a < DOMAIN_AXES.length; a++) {
            domain[a][0] = Double.POSITIVE_INFINITY;
            domain[a][1] = Double.NEGATIVE_INFINITY;
            for (int t = 0; t < NONWALL_BOUNDARIES.length; t++) {
                domain[a][0] = Math.min(domain[a][0], ext[t][a][0]);
                domain[a][1] = Math.max(domain[a][1], ext[t][a][1]);
            }
        }
        for (int a = 0; a < DOMAIN_AXES.length; a++) {
            if (!(domain[a][1] > domain[a][0])) {
                throw new RuntimeException("run_macro: domain along " + DOMAIN_AXES[a] + " read as ["
                    + domain[a][0] + ", " + domain[a][1] + "] D; max is not above min.");
            }
            log("domain " + DOMAIN_AXES[a] + "_D read=[" + domain[a][0] + ", " + domain[a][1] + "]");
        }
        checkDomainExtent(props, domain);
        logFaceNormals(ext, NONWALL_BOUNDARIES.length);
    }

    private void removeTemporaryReports(List<Report> temps) {
        if (temps.isEmpty()) {
            return;
        }
        List<String> names = new ArrayList<String>();
        for (int i = 0; i < temps.size(); i++) {
            names.add(temps.get(i).getPresentationName());
        }
        sim.getReportManager().removeObjects(temps);
        for (int i = 0; i < names.size(); i++) {
            if (reportExists(names.get(i))) {
                throw new RuntimeException("run_macro: temporary report '" + names.get(i)
                    + "' still present after removal.");
            }
        }
        log("temporary reports removed: " + names.size());
    }

    private void logFaceNormals(double[][][] ext, int first) {
        double[] centre = new double[DOMAIN_AXES.length];
        for (int a = 0; a < DOMAIN_AXES.length; a++) {
            double lo = Double.POSITIVE_INFINITY;
            double hi = Double.NEGATIVE_INFINITY;
            for (int t = first; t < ext.length; t++) {
                lo = Math.min(lo, ext[t][a][0]);
                hi = Math.max(hi, ext[t][a][1]);
            }
            centre[a] = 0.5 * (lo + hi);
        }
        for (int t = first; t < ext.length; t++) {
            String face = WALL_BOUNDARIES[t - first];
            int flat = -1;
            int flatCount = 0;
            for (int a = 0; a < DOMAIN_AXES.length; a++) {
                if (ext[t][a][1] - ext[t][a][0] <= DOMAIN_TOLERANCE_D) {
                    flat = a;
                    flatCount++;
                }
            }
            if (flatCount != 1) {
                log("face_normal " + face + "=undetermined (" + flatCount + " flat axes)");
                unresolved("outward normal of " + face + " not determined: " + flatCount + " flat axes");
                continue;
            }
            double plane = 0.5 * (ext[t][flat][0] + ext[t][flat][1]);
            boolean minus = plane < centre[flat];
            log("face_normal " + face + "=" + (minus ? "-" : "+") + DOMAIN_AXES[flat]
                + " (cube_" + DOMAIN_AXES[flat] + (minus ? "minus" : "plus") + ") plane_"
                + DOMAIN_AXES[flat] + "_D=" + plane);
        }
    }

    private double[][] declaredDomain(Properties p, boolean allOrNone) {
        double[][] out = new double[DOMAIN_AXES.length][];
        int declared = 0;
        for (int a = 0; a < DOMAIN_AXES.length; a++) {
            String key = "domain_" + DOMAIN_AXES[a] + "_D";
            if (p.getProperty(key) == null) {
                continue;
            }
            String v = requireProperty(p, key);
            String[] parts = v.split(",", -1);
            if (parts.length != 2) {
                throw new RuntimeException("run_macro: property '" + key + "' must be '<min>,<max>', got '" + v + "'.");
            }
            out[a] = new double[2];
            for (int m = 0; m < 2; m++) {
                try {
                    out[a][m] = Double.parseDouble(parts[m].trim());
                } catch (NumberFormatException e) {
                    throw new RuntimeException("run_macro: property '" + key + "' is not two numbers: '" + v + "'.");
                }
            }
            if (!(out[a][1] > out[a][0])) {
                throw new RuntimeException("run_macro: property '" + key + "' max is not above min: '" + v + "'.");
            }
            declared++;
        }
        if (declared == 0) {
            return null;
        }
        if (allOrNone && declared != DOMAIN_AXES.length) {
            throw new RuntimeException("run_macro: declare all of domain_x_D, domain_y_D, domain_z_D or none; "
                + declared + " found.");
        }
        return out;
    }

    private void checkDomainExtent(Properties p, double[][] ext) {
        double[][] declared = declaredDomain(p, false);
        if (declared == null) {
            log("domain: no domain_*_D declared, not checked");
            return;
        }
        for (int a = 0; a < DOMAIN_AXES.length; a++) {
            if (declared[a] == null) {
                continue;
            }
            String key = "domain_" + DOMAIN_AXES[a] + "_D";
            for (int m = 0; m < 2; m++) {
                if (!(Math.abs(ext[a][m] - declared[a][m]) <= DOMAIN_TOLERANCE_D)) {
                    throw new RuntimeException("run_macro: domain " + (m == 0 ? "min" : "max") + " along "
                        + DOMAIN_AXES[a] + " read " + ext[a][m] + " D, declared " + declared[a][m] + " D in '"
                        + key + "' (tolerance " + DOMAIN_TOLERANCE_D + " D).");
                }
            }
            log("domain " + key + " declared=[" + declared[a][0] + ", " + declared[a][1] + "] matches within "
                + DOMAIN_TOLERANCE_D + " D");
        }
    }

    private double optionalPositiveDouble(Properties p, String key, double dflt) {
        if (p.getProperty(key) == null) {
            return dflt;
        }
        String v = requireProperty(p, key);
        double d;
        try {
            d = Double.parseDouble(v);
        } catch (NumberFormatException e) {
            throw new RuntimeException("run_macro: property '" + key + "' is not a number: '" + v + "'.");
        }
        if (!(d > 0.0) || Double.isInfinite(d)) {
            throw new RuntimeException("run_macro: property '" + key + "' must be a positive number, got " + d + ".");
        }
        return d;
    }

    private long cellCount() {
        double c = value("LLM_cell_count");
        long n = (long) c;
        if (Double.isNaN(c) || Double.isInfinite(c) || n <= 0 || (double) n != c) {
            throw new RuntimeException("run_macro: report 'LLM_cell_count' returned " + c
                + ", not a positive whole cell count.");
        }
        return n;
    }

    // version, build and platform come from the "Version:" fields of the session's Summary Report.
    private static final String ENVIRONMENT_SOLVER = "Simcenter STAR-CCM+";
    private static final String[] ENVIRONMENT_KEYS = { "version", "build", "platform", "precision" };
    private static final String[] ENVIRONMENT_FIELDS = { "PresentationVersion", "ReleaseNumber", "BuildArch", "BuildEnv" };
    private String environmentCache;

    private String environmentBlock() {
        if (environmentCache != null) {
            return environmentCache;
        }
        String text = "";
        File html = null;
        try {
            html = File.createTempFile("run_macro_report", ".html");
            new SimulationSummaryReporter().report(sim, html.getAbsolutePath());
            text = new String(java.nio.file.Files.readAllBytes(html.toPath()), StandardCharsets.UTF_8);
        } catch (Exception e) {
            unresolved("environment: Summary Report not written: " + e.getMessage());
        } finally {
            if (html != null && html.exists() && !html.delete()) {
                html.deleteOnExit();
            }
        }
        text = text.replaceAll("<[^>]*>", " ").replace("&nbsp;", " ").replaceAll("[ \\t]+", " ");
        StringBuilder b = new StringBuilder();
        b.append("  \"environment\": {\n");
        b.append("    \"solver\": ").append(str(ENVIRONMENT_SOLVER));
        for (int k = 0; k < ENVIRONMENT_KEYS.length; k++) {
            String v = reportField(text, ENVIRONMENT_FIELDS[k]);
            if ("precision".equals(ENVIRONMENT_KEYS[k])) {
                // precision comes from SystemInformation.isDoublePrecision(); BuildEnv is only logged.
                log("environment: BuildEnv in the Summary Report = " + v);
                v = sim.getSystemInformation().isDoublePrecision() ? "double" : "mixed";
            }
            if (v == null) {
                unresolved("environment." + ENVIRONMENT_KEYS[k] + " null: " + ENVIRONMENT_FIELDS[k]
                    + " not found in the Summary Report");
            }
            b.append(",\n    ").append(str(ENVIRONMENT_KEYS[k])).append(": ").append(str(v));
        }
        b.append("\n  }");
        environmentCache = b.toString();
        log("environment: " + environmentCache.replace("\n", " "));
        return environmentCache;
    }

    private static String reportField(String text, String field) {
        java.util.regex.Matcher m = java.util.regex.Pattern
            .compile("\\b" + field + ": ([^|\\r\\n]+?)\\s*(\\||\\r|\\n|$)").matcher(text);
        if (!m.find()) {
            return null;
        }
        String v = m.group(1).trim();
        return v.length() == 0 ? null : v;
    }

    private static String num(double v) {
        if (Double.isNaN(v) || Double.isInfinite(v)) {
            return "null";
        }
        return Double.toString(v);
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

    private void log(String s) {
        logLines.add(s);
        sim.println("run_macro: " + s);
    }

    private void created(String s) {
        createdObjects.add(s);
        log("created " + s);
    }

    private void found(String s) {
        foundObjects.add(s);
    }

    private void modified(String object, String property, String oldValue, String newValue) {
        modifiedObjects.add(object + " | " + property + " | old=" + oldValue + " | new=" + newValue);
    }

    private void precondition(String s) {
        preconditionsChecked.add(s);
    }

    private void unresolved(String s) {
        unresolvedNotes.add(s);
    }

    private File sessionRelativeDir(String relative) {
        File base;
        String sessionDir = sim.getSessionDir();
        if (sessionDir != null && sessionDir.length() > 0) {
            base = new File(sessionDir);
        } else {
            base = sim.getSessionDirFile();
        }
        File dir = new File(base, relative);
        if (!dir.isDirectory() && !dir.mkdirs()) {
            throw new RuntimeException("run_macro: could not create output directory '" + relative + "'.");
        }
        return dir;
    }

    private void writeTextFile(File f, String content) {
        BufferedWriter w = null;
        try {
            w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(f), StandardCharsets.UTF_8));
            w.write(content);
        } catch (Exception e) {
            throw new RuntimeException("run_macro: could not write '" + f.getName() + "': " + e.getMessage());
        } finally {
            if (w != null) {
                try {
                    w.close();
                } catch (Exception ignored) {
                }
            }
        }
    }

    private String prepareRunLogBody(double baseSizeOverD, double baseSize, double cells) {
        StringBuilder sb = new StringBuilder();
        sb.append("run_macro run_log -- mode=prepare").append('\n');
        sb.append("base_size_over_D=").append(baseSizeOverD).append('\n');
        sb.append("base_size_m=").append(baseSize).append('\n');
        sb.append("mesh_cells=").append(cells).append('\n');
        appendList(sb, "OBJECTS CREATED", createdObjects);
        appendList(sb, "OBJECTS FOUND AND LEFT ALONE", foundObjects);
        appendList(sb, "OBJECTS MODIFIED (name | property | old | new)", modifiedObjects);
        appendList(sb, "TRACE", logLines);
        appendList(sb, "UNRESOLVED", unresolvedNotes);
        return sb.toString();
    }

    private String runRunLogBody(int reTarget, ConvergenceState st, double wallclockSolveS) {
        StringBuilder sb = new StringBuilder();
        sb.append("run_macro run_log -- mode=run").append('\n');
        sb.append("re_target=").append(reTarget).append('\n');
        sb.append("iterations=").append(st.iterations).append('\n');
        sb.append("status=").append(st.status).append('\n');
        sb.append("wallclock_solve_s=").append(wallclockSolveS).append('\n');
        appendList(sb, "PRECONDITIONS CHECKED", preconditionsChecked);
        appendList(sb, "OBJECTS CREATED", createdObjects);
        appendList(sb, "OBJECTS MODIFIED (name | property | old | new)", modifiedObjects);
        appendList(sb, "TRACE", logLines);
        appendList(sb, "UNRESOLVED", unresolvedNotes);

        int expectedSamples = WINDOW_ITERATIONS / SAMPLING_INTERVAL;
        sb.append('\n').append("VERIFICATION LOG").append('\n');
        sb.append('\n').append("constants as compiled").append('\n');
        sb.append("  SAMPLING_INTERVAL=").append(SAMPLING_INTERVAL).append('\n');
        sb.append("  WINDOW_ITERATIONS=").append(WINDOW_ITERATIONS).append('\n');
        sb.append("  DISCARD_ITERATIONS=").append(DISCARD_ITERATIONS).append('\n');
        sb.append("  MAX_WINDOWS=").append(MAX_WINDOWS).append('\n');
        sb.append("  MAX_ITERATIONS=").append(MAX_ITERATIONS).append('\n');
        sb.append("  K_GATE=").append(K_GATE).append('\n');
        sb.append("  K_SD=").append(K_SD).append('\n');
        sb.append("  MIN_CYCLES=").append(MIN_CYCLES).append('\n');
        sb.append("  HYSTERESIS_SD=").append(HYSTERESIS_SD).append('\n');
        sb.append("  CONVERGED_SD=").append(CONVERGED_SD).append('\n');
        sb.append("  MASS_IMBALANCE_LIMIT=").append(MASS_IMBALANCE_LIMIT).append('\n');
        sb.append("  MASS_IMBALANCE_GRACE_ITERATIONS=").append(MASS_IMBALANCE_GRACE_ITERATIONS).append('\n');
        sb.append("samples per closed window=").append(expectedSamples)
          .append(" (WINDOW_ITERATIONS / SAMPLING_INTERVAL)").append('\n');
        sb.append("windows closed=").append(st.windowsClosed).append('\n');
        for (int k = 0; k < st.windowsClosed; k++) {
            int from = DISCARD_ITERATIONS + k * WINDOW_ITERATIONS;
            sb.append("  window ").append(k + 1).append(" (iterations ").append(from).append('-')
              .append(from + WINDOW_ITERATIONS).append(", samples=").append(st.samplesPerWindow).append(')').append('\n');
            for (int q = 0; q < QUANTITIES.length; q++) {
                WindowStats ws = st.windows.get(q).get(k);
                sb.append("    ").append(QUANTITIES[q]).append(": m=").append(ws.mean)
                  .append(" s=").append(ws.sd).append(" n_cycles=").append(ws.nCycles).append('\n');
            }
        }
        if (st.windowsClosed > 0 && st.samplesPerWindow != expectedSamples) {
            throw new RuntimeException("run_macro: closed windows hold " + st.samplesPerWindow
                + " samples, expected exactly " + expectedSamples + ".");
        }
        return sb.toString();
    }

    private static void appendList(StringBuilder sb, String title, List<String> items) {
        sb.append('\n').append(title).append('\n');
        if (items.isEmpty()) {
            sb.append("  (none)").append('\n');
        }
        for (int i = 0; i < items.size(); i++) {
            sb.append("  - ").append(items.get(i)).append('\n');
        }
    }

    private void writeRunLog(String body, File dir) {
        writeTextFile(new File(dir, "run_log.txt"), body);
    }
}
