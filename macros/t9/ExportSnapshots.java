// ExportSnapshots.java
// Part 9 chain, first step. Simcenter STAR-CCM+ 2606; compiled and run there on the case below.
//
// Karman vortex street, Re = 100, non-dimensional (rho = U = D = 1, mu = 0.01), region "fluid", 2D
// (z = 0 plane, per build_karman.java's convertTo2d on the z=0 cell faces).
//
// Grid: a fixed uniform sampling grid so every snapshot shares the same nodes. Built as a
// PlaneProbePart (not ResampledVolumePart: that resampler is adaptive/octree-based and has no
// literal node count, so it cannot guarantee identical nodes across snapshots). Grid extent is
// given in multiples of D, resolution in literal point counts (nx, ny).
//
// Fields: dimensionless field functions u_over_U, v_over_U and omega_D_over_U, built as
// UserFieldFunction definitions referencing the built-ins Velocity and VorticityVector and the
// global parameters U, D.
// VorticityVector[2] is the out-of-plane (z) component, the only non-zero one in this 2D case.
//
// Snapshots: once the flow is periodic (tU/D >= T9_SNAP_START_TUD, default 100.0, matching
// the periodic-by-tU/D=100 convention t8/setup_monitors.java uses for the same Re=100 case), write
// one CSV every T9_SNAP_EVERY_TUD (default 0.1) D/U over a window of T9_SNAP_WINDOW_TUD (default
// 200.0, i.e. tU/D 100 to 300). The cadence is in time: the step count per snapshot is derived from
// the solver time step and the macro throws if the cadence (or the window) is not a whole number of
// steps. Grid: NX x NY cells over x_D in [X0, X1], y_D in [Y0, Y1], defaults 240 x 120 over
// [-2, 10] x [-3, 3] (241 x 121 vertices, spacing 0.05); overridable with T9_SNAP_NX, T9_SNAP_NY,
// T9_SNAP_X0_D, T9_SNAP_X1_D, T9_SNAP_Y0_D, T9_SNAP_Y1_D. snapshot_index.csv (file,step,tU_D) is
// written next to the snapshots, one row per snapshot. Every T9_SNAP_* key is read from the
// environment first, then from the optional t9_snapshots.properties in the simulation's directory,
// then the default. After the window the simulation is saved as <stem>_end.sim next to the input
// (T9_SNAP_SAVE_AS renames it, "none" skips it; the input .sim is never overwritten). Numbers in
// the CSVs use 6 significant digits. Dimensionless x_D, y_D come from an
// XyzInternalTable extraction (pattern: t8/export_stats.java).
//
// ScalarPhysicalQuantity.getSIValue() ("Get the value of the quantity in SI units.") gives dt below.
// SimulationIterator.step(int, boolean) is relative: it advances that many steps from where it is.

import java.io.*;
import java.util.*;

import star.common.*;
import star.vis.*;
import star.base.neo.*;

public class ExportSnapshots extends StarMacro {

    // --- Grid resolution in cells (vertices are NX+1 by NY+1), identical for every snapshot ---
    // Fields (not static initialisers) because they come from the environment or the properties
    // file, which are only reachable once the simulation is known; set by loadConfig().
    private int NX;
    private int NY;

    // --- Grid extent, in multiples of D, in the region's own coordinate system ---
    private double X0_D;
    private double X1_D;
    private double Y0_D;
    private double Y1_D;

    private static final String PROPERTIES_NAME = "t9_snapshots.properties";
    private final Properties fileProps = new Properties();
    private File saveTarget;

    // --- Run-and-export window and cadence, in tU/D, overridable via environment variables ---
    private static final double SNAP_START_TUD = 100.0;
    private static final double SNAP_WINDOW_TUD = 200.0;
    private static final double SNAP_EVERY_TUD = 0.1;

    // A vertex absent from the export must satisfy r^2 < 0.25 + this; vertices on the wall
    // (e.g. (0.3, 0.4) on a 0.05 lattice) sit at r^2 = 0.25 up to float rounding.
    private static final double BODY_TOL = 1e-9;

    private static final String INDEX_NAME = "snapshot_index.csv";

    private static final String[] SNAPSHOT_FIELDS = {"u_over_U", "v_over_U", "omega_D_over_U"};

    public void execute() {
        try {
            run();
        } catch (Throwable t) {
            StringWriter sw = new StringWriter();
            t.printStackTrace(new PrintWriter(sw));
            String trace = sw.toString();
            // System.exit(1) here would kill the server before printStackTrace's output (stderr)
            // reached the log; sim.println goes through the server's own logging instead, so it
            // survives. Then rethrow so STAR still reports the macro as failed.
            try {
                getActiveSimulation().println("ExportSnapshots: FAILED:\n" + trace);
            } catch (Throwable loggingFailed) {
                System.err.println(trace);
            }
            throw new RuntimeException("ExportSnapshots failed: " + t, t);
        }
    }

    // Split from execute() so a thrown exception reaches the catch above and is logged/rethrown
    // (batch mode otherwise reports the macro as having run even when it threw partway through).
    private void run() {

        Simulation sim = getActiveSimulation();
        double d = parameter(sim, "D");
        double uInf = parameter(sim, "U");

        loadConfig(sim);

        sim.getSimulationIterator().getAutoSave().setAutoSaveBatch(false);

        PlaneProbePart grid = snapshotGrid(sim, d);

        FieldFunctionManager ffMgr = sim.getFieldFunctionManager();
        FieldFunction uOverU = userFF(ffMgr, "u_over_U", "$${Velocity}[0]/${U}");
        FieldFunction vOverU = userFF(ffMgr, "v_over_U", "$${Velocity}[1]/${U}");
        FieldFunction omegaDOverU = userFF(ffMgr, "omega_D_over_U", "$${VorticityVector}[2]*${D}/${U}");
        // x_D, y_D are NOT taken from field functions: on a PlaneProbePart, $Position (and any
        // UserFieldFunction built on it) came back as DBL_MAX on every row of a run in 2606 --
        // undefined on this part's representation. The table's own "X (m)"/"Y (m)" coordinate
        // columns are correct, so x_D/y_D are computed from those in writeWithHeader instead.

        sim.println("ExportSnapshots: grid '" + grid.getPresentationName()
            + "' ready, " + NX + " x " + NY + " cells, " + (NX + 1) + " x " + (NY + 1)
            + " nodes, U_inf = " + uInf + ", D = " + d + ".");
        sim.println("ExportSnapshots: field functions '" + uOverU.getFunctionName() + "', '"
            + vOverU.getFunctionName() + "', '" + omegaDOverU.getFunctionName() + "' ready.");

        runAndExport(sim, grid, d, uInf);
    }

    // Advances the solver past the periodic transient, then steps the step count of SNAP_EVERY_TUD at a
    // time, writing one CSV per stop, over a window of SNAP_WINDOW_TUD past the start.
    private void runAndExport(Simulation sim, PlaneProbePart grid, double d, double uInf) {

        double startTud = envDouble("T9_SNAP_START_TUD", SNAP_START_TUD);
        double windowTud = envDouble("T9_SNAP_WINDOW_TUD", SNAP_WINDOW_TUD);
        double everyTud = envDouble("T9_SNAP_EVERY_TUD", SNAP_EVERY_TUD);

        ImplicitUnsteadySolver solver =
            (ImplicitUnsteadySolver) sim.getSolverManager().getSolver(ImplicitUnsteadySolver.class);
        double dt = solver.getTimeStep().getSIValue();
        double tUnit = d / uInf;

        double everyExact = everyTud * tUnit / dt;
        int everySteps = (int) Math.round(everyExact);
        if (everySteps < 1 || Math.abs(everyExact - everySteps) > 1e-6 * Math.max(1.0, everyExact)) {
            throw new RuntimeException("ExportSnapshots: cadence " + everyTud + " D/U is "
                + everyExact + " solver steps (dt = " + dt + " s, D/U = " + tUnit
                + " s), not a whole number.");
        }
        int windowSteps = (int) Math.round(windowTud * tUnit / dt);
        if (windowSteps < everySteps || windowSteps % everySteps != 0) {
            throw new RuntimeException("ExportSnapshots: window " + windowTud + " D/U is "
                + windowSteps + " steps, not a positive multiple of the " + everySteps
                + "-step cadence.");
        }

        SimulationIterator iterator = sim.getSimulationIterator();
        int currentStep = iterator.getCurrentTimeLevel();
        int startStep = (int) Math.round(startTud * tUnit / dt);

        if (startStep > currentStep) {
            sim.println("ExportSnapshots: advancing to tU/D = " + startTud
                + " (step " + startStep + ") before the export window.");
            iterator.step(startStep - currentStep, true);
        } else {
            startStep = currentStep;
            sim.println("ExportSnapshots: already past tU/D = " + startTud
                + " (step " + currentStep + "); starting export window now at the current step.");
        }
        int endStep = startStep + windowSteps;

        File outDir = new File(sim.getSessionDir(), "work" + File.separator + "snapshots_raw");
        outDir.mkdirs();

        int step = iterator.getCurrentTimeLevel();
        int snapshotIndex = 0;
        // The index is written row by row so a crash mid-window still leaves a usable index.
        try (PrintWriter idx = new PrintWriter(new FileWriter(new File(outDir, INDEX_NAME)))) {
            idx.println("file,step,tU_D");
            while (step < endStep) {
                iterator.step(everySteps, true);
                step = iterator.getCurrentTimeLevel();
                double tUD = step * dt / tUnit;
                writeSnapshot(sim, grid, outDir, snapshotIndex, tUD, d);
                idx.println(String.format(Locale.ROOT, "snapshot_%04d.csv,%d,%.6f",
                    snapshotIndex, step, tUD));
                idx.flush();
                snapshotIndex++;
            }
        } catch (IOException e) {
            throw new RuntimeException("ExportSnapshots: failed to write " + INDEX_NAME, e);
        }

        if (saveTarget != null) {
            sim.saveState(saveTarget.getPath());
            sim.println("ExportSnapshots: saved the simulation as " + saveTarget.getName() + ".");
        }

        double startTudActual = startStep * dt / tUnit;
        sim.println("ExportSnapshots: wrote " + snapshotIndex + " snapshot(s) to " + outDir.getName()
            + " over the window tU/D in [" + startTudActual + ", " + (startTudActual + windowTud) + "].");
    }

    // Reads the optional properties file from the simulation's directory and fixes the grid.
    private void loadConfig(Simulation sim) {
        File propsFile = new File(sim.getSessionDir(), PROPERTIES_NAME);
        if (propsFile.isFile()) {
            try (FileReader fr = new FileReader(propsFile)) {
                fileProps.load(fr);
            } catch (IOException e) {
                throw new RuntimeException("ExportSnapshots: cannot read " + PROPERTIES_NAME, e);
            }
            sim.println("ExportSnapshots: read " + PROPERTIES_NAME + " (" + fileProps.size() + " key(s)).");
        }
        NX = envInt("T9_SNAP_NX", 240);
        NY = envInt("T9_SNAP_NY", 120);
        X0_D = envDouble("T9_SNAP_X0_D", -2.0);
        X1_D = envDouble("T9_SNAP_X1_D", 10.0);
        Y0_D = envDouble("T9_SNAP_Y0_D", -3.0);
        Y1_D = envDouble("T9_SNAP_Y1_D", 3.0);

        // Resolved before the solver runs so a bad value fails now, not after the window.
        String saveAs = setting("T9_SNAP_SAVE_AS");
        if (saveAs != null && saveAs.equalsIgnoreCase("none")) {
            saveTarget = null;
            return;
        }
        File input = new File(sim.getSessionPath());
        String name;
        if (saveAs == null) {
            String in = input.getName();
            name = (in.toLowerCase(Locale.ROOT).endsWith(".sim") ? in.substring(0, in.length() - 4) : in)
                + "_end.sim";
        } else {
            name = saveAs.toLowerCase(Locale.ROOT).endsWith(".sim") ? saveAs : saveAs + ".sim";
            if (name.contains("/") || name.contains("\\")) {
                throw new RuntimeException("ExportSnapshots: T9_SNAP_SAVE_AS must be a file name, not a path.");
            }
        }
        saveTarget = new File(input.getAbsoluteFile().getParentFile(), name);
        if (saveTarget.equals(input.getAbsoluteFile())) {
            throw new RuntimeException("ExportSnapshots: refusing to overwrite the input simulation '"
                + input.getName() + "'; set T9_SNAP_SAVE_AS to another name or none.");
        }
    }

    // Environment first, then the properties file; null when neither defines the key.
    private String setting(String name) {
        String v = System.getenv(name);
        if (v == null) {
            v = fileProps.getProperty(name);
        }
        return v == null || v.trim().isEmpty() ? null : v.trim();
    }

    private int envInt(String name, int fallback) {
        String v = setting(name);
        return v != null ? Integer.parseInt(v) : fallback;
    }

    private double envDouble(String name, double fallback) {
        String v = setting(name);
        return v != null ? Double.parseDouble(v) : fallback;
    }

    // One instantaneous snapshot: extracts the grid's field functions via an XyzInternalTable
    // (pattern: t8/export_stats.java), then rewrites the CSV with a 3-line comment header recording
    // t*U_inf/D, the grid definition, and that the values are instantaneous (not time-averaged).
    private void writeSnapshot(Simulation sim, PlaneProbePart grid, File outDir, int index, double tUD,
            double d) {

        FieldFunctionManager ffMgr = sim.getFieldFunctionManager();
        List<FieldFunction> columns = new ArrayList<>();
        for (String name : SNAPSHOT_FIELDS) {
            columns.add(ffMgr.getFunction(name));
        }

        TableManager tableMgr = sim.getTableManager();
        XyzInternalTable table;
        if (tableMgr.has("snapshot_table")) {
            table = (XyzInternalTable) tableMgr.getTable("snapshot_table");
        } else {
            table = tableMgr.createTable(XyzInternalTable.class);
            table.setPresentationName("snapshot_table");
        }
        table.getParts().setObjects(grid);
        table.setFieldFunctions(new NeoObjectVector(columns.toArray()));
        table.setRepresentation(sim.getRepresentationManager().getDefaultFvRepresentation());
        table.extract();

        File raw = new File(outDir, "snapshot_raw.csv");
        table.export(raw.getAbsolutePath(), ",");

        List<String> wanted = new ArrayList<>(Arrays.asList("x_D", "y_D"));
        wanted.addAll(Arrays.asList(SNAPSHOT_FIELDS));
        File out = new File(outDir, String.format("snapshot_%04d.csv", index));
        writeWithHeader(sim, raw, out, wanted, tUD, index, d);
        raw.delete();
    }

    // Copies the wanted columns, in order, from STAR's export, dropping its own header and the X,
    // Y, Z coordinate columns (in m), and prepending a comment header with t*U_inf/D, the grid
    // definition and an instantaneous-values marker. No absolute path, user name or other external
    // identifier is written: the grid description below is in grid-local, dimensionless
    // terms only.
    //
    // The PlaneProbePart is NX x NY cells, so its nodes are the (NX+1) x (NY+1) vertices of that
    // cell grid, spaced at (x1-x0)/NX and (y1-y0)/NY (confirmed against a real export: the raw step
    // was 12/200 = 0.06, i.e. (x1-x0)/nx, not (x1-x0)/(nx-1) -- 201 points at that step span exactly
    // [-2, 10]). The XyzInternalTable extracts on the PlaneProbePart's region input ("fluid"), and
    // that region has the cylinder cut out of it, so vertices that fall inside the cylinder are
    // never emitted at all: the raw row count is ~24067 against a full lattice of 201*121 = 24321,
    // a deficit of ~254, matching pi/4 / (0.06*0.05) ~= 262 cylinder-interior cells -- not a surplus
    // of "boundary-conforming extra points" as a smaller, 200 x 120-point reading of the grid would
    // suggest. Every analytic lattice vertex is therefore classified as present (found in the raw
    // table, within float tolerance of its analytic coordinate) or absent; every absent vertex must
    // satisfy x_D^2 + y_D^2 < 0.25 (inside the D=1 cylinder) or the run fails loudly, since that is
    // the only legitimate reason STAR would omit it. The output lists only the present vertices, in
    // lattice order.
    private void writeWithHeader(Simulation sim, File in, File out, List<String> wanted, double tUD,
            int index, double d) {
        // wanted is {"x_D", "y_D", <SNAPSHOT_FIELDS...>}; x_D/y_D are not columns in the raw
        // export (removed after the DBL_MAX readings: $Position is undefined on this part's
        // XyzInternalTable representation). Instead the raw "X (m)"/"Y (m)" columns are read and
        // divided by d here, and only the SNAPSHOT_FIELDS columns are looked up by name.
        List<String> fieldColumns = wanted.subList(2, wanted.size());

        List<double[]> coords = new ArrayList<>();
        List<String> dataRows = new ArrayList<>();
        TreeMap<Double, Integer> xCounts = new TreeMap<>();
        TreeMap<Double, Integer> yCounts = new TreeMap<>();

        try (BufferedReader br = new BufferedReader(new FileReader(in))) {
            String[] header = br.readLine().split(",");
            int xCol = -1;
            int yCol = -1;
            int[] idx = new int[fieldColumns.size()];
            Arrays.fill(idx, -1);
            for (int j = 0; j < header.length; j++) {
                String h = header[j].replace("\"", "").replaceAll("\\s*[(\\[].*$", "").trim();
                if (h.equals("X")) {
                    xCol = j;
                } else if (h.equals("Y")) {
                    yCol = j;
                }
                for (int k = 0; k < fieldColumns.size(); k++) {
                    if (h.equals(fieldColumns.get(k))) {
                        idx[k] = j;
                    }
                }
            }
            if (xCol < 0 || yCol < 0) {
                throw new RuntimeException("ExportSnapshots: column 'X' or 'Y' not in " + in);
            }
            for (int k = 0; k < idx.length; k++) {
                if (idx[k] < 0) {
                    throw new RuntimeException("ExportSnapshots: column '" + fieldColumns.get(k)
                        + "' not in " + in);
                }
            }

            String line;
            while ((line = br.readLine()) != null) {
                if (line.isEmpty()) {
                    continue;
                }
                String[] cells = line.split(",");
                // STAR quotes every field in this export, not just the header (seen in the log
                // of a run in 2606), so each cell needs the same quote-stripping as the header
                // before parsing -- trim() alone leaves the literal quote characters in place.
                double xd = Double.parseDouble(cell(cells, xCol)) / d;
                double yd = Double.parseDouble(cell(cells, yCol)) / d;

                StringBuilder row = new StringBuilder();
                row.append(sig6(xd)).append(",").append(sig6(yd));
                for (int k = 0; k < idx.length; k++) {
                    row.append(",").append(sig6(Double.parseDouble(cell(cells, idx[k]))));
                }
                coords.add(new double[] {xd, yd});
                dataRows.add(row.toString());
                xCounts.merge(xd, 1, Integer::sum);
                yCounts.merge(yd, 1, Integer::sum);
            }
        } catch (IOException e) {
            throw new RuntimeException("ExportSnapshots: failed to read " + in, e);
        }

        // Unused now that the analytic vertex lattice below is trusted directly, but left in place
        // as evidence of the per-coordinate recurrence counts a future debugging pass might want.
        xCounts.size();
        yCounts.size();

        // The lattice is the (NX+1) x (NY+1) vertices of the NX x NY-cell PlaneProbePart, spaced at
        // (x1-x0)/NX and (y1-y0)/NY (confirmed correct: see the method comment above). Snap every
        // raw row onto its nearest vertex index and keep it there if it lands within half a cell;
        // that is generous enough for float round-trip error but tight enough that a row genuinely
        // off the lattice (a bug, not a cylinder-cutout omission) is still caught as "off-grid"
        // rather than silently merged into a neighboring vertex.
        int nxv = NX + 1;
        int nyv = NY + 1;
        double dx = (X1_D - X0_D) / NX;
        double dy = (Y1_D - Y0_D) / NY;
        String[] rows = new String[nxv * nyv];
        int droppedOffGrid = 0;
        int droppedDuplicate = 0;
        for (int n = 0; n < coords.size(); n++) {
            double xd = coords.get(n)[0];
            double yd = coords.get(n)[1];
            int ix = (int) Math.round((xd - X0_D) / dx);
            int iy = (int) Math.round((yd - Y0_D) / dy);
            boolean onGrid = ix >= 0 && ix < nxv && iy >= 0 && iy < nyv
                && Math.abs(xd - (X0_D + ix * dx)) <= 0.49 * dx
                && Math.abs(yd - (Y0_D + iy * dy)) <= 0.49 * dy;
            if (!onGrid) {
                droppedOffGrid++;
                continue;
            }
            int cellIdx = iy * nxv + ix;
            if (rows[cellIdx] != null) {
                droppedDuplicate++;
            }
            rows[cellIdx] = dataRows.get(n);
        }
        if (droppedOffGrid > 0 || droppedDuplicate > 0) {
            sim.println("ExportSnapshots: snapshot_" + String.format("%04d", index) + " dropped "
                + droppedOffGrid + " off-grid and " + droppedDuplicate
                + " duplicate row(s) from the raw export.");
        }

        // Every vertex absent from the raw table must be inside the D=1 cylinder (the only
        // legitimate reason STAR would not emit it); anything else is a genuine, unexplained
        // deficit and must fail loudly rather than ship a silently short CSV.
        int emitted = 0;
        int absent = 0;
        for (int iy = 0; iy < nyv; iy++) {
            for (int ix = 0; ix < nxv; ix++) {
                int cellIdx = iy * nxv + ix;
                if (rows[cellIdx] != null) {
                    emitted++;
                    continue;
                }
                absent++;
                double xd = X0_D + ix * dx;
                double yd = Y0_D + iy * dy;
                if (xd * xd + yd * yd >= 0.25 + BODY_TOL) {
                    throw new RuntimeException("ExportSnapshots: lattice vertex (x_D=" + xd + ", y_D="
                        + yd + ") is missing from " + in + " but is not inside the D=1 cylinder "
                        + "(x_D^2 + y_D^2 = " + (xd * xd + yd * yd) + " >= 0.25 + tol): unexplained deficit.");
                }
            }
        }
        if (emitted + absent != nxv * nyv) {
            throw new RuntimeException("ExportSnapshots: lattice accounting mismatch in " + in + ": "
                + emitted + " emitted + " + absent + " absent != " + (nxv * nyv) + " total vertices.");
        }

        try (PrintWriter pw = new PrintWriter(new FileWriter(out))) {
            pw.println("# t*U_inf/D = " + String.format(Locale.ROOT, "%.6f", tUD));
            pw.println("# grid: nodes " + nxv + " x " + nyv + ", x_D in [" + X0_D + ", " + X1_D
                + "], y_D in [" + Y0_D + ", " + Y1_D + "], " + absent + " nodes inside the body omitted");
            pw.println("# values are instantaneous, not time-averaged");
            pw.println(String.join(",", wanted));
            for (String r : rows) {
                if (r != null) {
                    pw.println(r);
                }
            }
        } catch (IOException e) {
            throw new RuntimeException("ExportSnapshots: failed to write " + out, e);
        }
    }

    // 6 significant digits keeps a snapshot small; the lattice snap runs on the unrounded values.
    private static String sig6(double v) {
        return String.format(Locale.ROOT, "%.6g", v);
    }

    // Strips quotes and surrounding whitespace from a raw CSV data cell. STAR quotes every
    // field in this export, not just the header, so the same stripping the header gets is
    // needed before Double.parseDouble on a data cell.
    private String cell(String[] cells, int j) {
        return cells[j].replace("\"", "").trim();
    }

    // Idempotent dimensionless scalar field function, defined in terms of the built-in
    // Velocity/VorticityVector functions and the global parameters U, D.
    private FieldFunction userFF(FieldFunctionManager ffMgr, String name, String definition) {
        UserFieldFunction ff;
        if (ffMgr.has(name)) {
            ff = (UserFieldFunction) ffMgr.getFunction(name);
        } else {
            ff = ffMgr.createFieldFunction();
            ff.setFunctionName(name);
            ff.setPresentationName(name);
        }
        ff.getTypeOption().setSelected(FieldFunctionTypeOption.Type.SCALAR);
        ff.setDefinition(definition);
        return ff;
    }

    // Reads a scalar global parameter's SI value; throws if missing (run mode creates nothing).
    private double parameter(Simulation sim, String name) {
        GlobalParameterManager paramMgr = sim.get(GlobalParameterManager.class);
        if (!paramMgr.has(name)) {
            throw new RuntimeException("ExportSnapshots: missing global parameter '" + name + "'.");
        }
        return ((ScalarGlobalParameter) paramMgr.getObject(name)).getQuantity().getSIValue();
    }

    // Idempotent fixed-node sampling grid: a z=0 plane spanning
    // [X0_D, X1_D] x [Y0_D, Y1_D] * D, at NX x NY resolution.
    private PlaneProbePart snapshotGrid(Simulation sim, double d) {
        PartManager partMgr = sim.getPartManager();
        String name = "snapshot_grid";

        DoubleVector origin = new DoubleVector(new double[] {X0_D * d, Y0_D * d, 0.0});
        DoubleVector point1 = new DoubleVector(new double[] {X1_D * d, Y0_D * d, 0.0});
        DoubleVector point2 = new DoubleVector(new double[] {X0_D * d, Y1_D * d, 0.0});

        // PartManager.getPart(String) throws on a missing name (as t7/run_macro.java relies on),
        // it does not return null; hasObject(String) is the safe idempotent check.
        // A part found by this name is discarded rather than reused: a prior buggy run could have
        // created it with empty inputs (see below), and PlaneProbePart/AbstractPointPart expose no
        // setter to fix inputs after construction (per the API documentation of both classes) -- the only
        // way to guarantee correct inputs is to remove and recreate. PartManager.deletePart(Part) is
        // Deprecated since 18.04 in favor of the inherited ClientServerObjectManager.remove(T), used
        // here (API documentation of star/common/PartManager).
        Object existing = partMgr.hasObject(name);
        if (existing != null) {
            partMgr.remove((Part) existing);
        }

        Region fluid = sim.getRegionManager().getRegion("fluid");
        PlaneProbePart grid = partMgr.createPlaneProbePart(
            new NeoObjectVector(new Object[] {fluid}), origin, point1, point2, NX, NY);
        grid.setPresentationName(name);

        grid.setOrigin(origin);
        grid.setPoint1(point1);
        grid.setPoint2(point2);
        grid.setNormal(new DoubleVector(new double[] {0.0, 0.0, 1.0}));
        grid.setXResolution(NX);
        grid.setYResolution(NY);

        return grid;
    }
}
