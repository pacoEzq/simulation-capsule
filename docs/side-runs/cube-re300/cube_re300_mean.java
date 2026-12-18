// cube_re300_mean.java -- time-mean field of the transient cube at Re 300 (full domain, mesh M), window of
// 2T = 142 t*U/D after t = 725 (725 -> 867). Two modes, chosen with CUBE_MODE; both open CUBE_SIM (or the
// active .sim when CUBE_SIM is unset). CUBE_SIM must be the COPY of cube_re0300_unsteady_t725.sim: run mode
// saves over it.
//   run      arms, once, the window objects: Field Mean Monitors cube_mean_ux, _uy, _uz (Velocity components)
//            and cube_mean_p (static pressure), and time-step report monitors cube_ts_tUD (t U/D), cube_ts_cd,
//            cube_ts_cl, cube_ts_cy on the case's reports cd, cl, cy; all every time step from the next time
//            level on. Then runs the remaining steps of the window, round((t1 - t)/dt), with the .sim's own
//            mesh, time step and inner iterations (nothing of them is set; dt is only checked against
//            CUBE_DT); Maximum Physical Time is put at t1 + dt/2 so the step count, not the criterion, ends the
//            run, and the final time is checked against t1. Saves the .sim under its own path every
//            CUBE_SAVE_EVERY steps (400 by default) and at the end. Last line: "CUBE done window=<t0>..<t1> steps=<n>".
//   extract  on the finished .sim, writes in user.dir/cube_re300_mean_out: coeffs.csv (cd, cl, cy = means over the
//            window of cube_ts_cd/cl/cy; Lr_D on the mean Ux at y = z = 0, from the base x/D = 0.5 to the sign
//            change; cp_base = area average on cube_back of (mean p - p_ref)/(0.5 rho U^2); p_ref_Pa = outlet
//            static pressure) and centerline_Ux.csv (mean Ux / U, x/D 0.5..5, step 0.05, y = z = 0).
//            Everything with D = U = rho = 1 as the base case. Does not save the .sim.
// Resume and double counting. The running sums of the field means and the report monitor histories live in
// the .sim and are saved in the same saveState as the solution, so a checkpoint holds both at the same time
// level; steps run after the last checkpoint are lost with the solution and simply run again. On reopen the
// macro never re-sets an existing window object (a change of its update settings could restart or reset the
// mean; not checked), it only continues. It decides the window start from cube_ts_tUD: t0 = first sample - dt, and
// it refuses to run on unless there is exactly one sample per step since t0 (round((t - t0)/dt) samples,
// spaced dt, the last one at the current t): a duplicate or a gap would show there. If no window object
// exists and t has already passed 725 (e.g. a copy run on without them), the window is re-armed from the
// current t and becomes [t, t + 142]; the macro writes "CUBE WARNING window shifted" in the log. Objects only
// partly present: error. t < 725: error.
// Launch: CUBE_MODE=run CUBE_SIM=<copy .sim> starccm+ -batch cube_re300_mean.java -np 16
//         CUBE_MODE=extract CUBE_SIM=<same .sim> starccm+ -batch cube_re300_mean.java
// Any exception is printed as "CUBE ERROR <class>: <message>" and the macro leaves with status 1.
package macro;

import java.io.*;
import java.util.*;
import star.base.neo.*;
import star.base.report.*;
import star.common.*;
import star.flow.*;
import star.vis.*;

public class cube_re300_mean extends StarMacro {

  private static final String TAG = "cube_re300_mean";
  private static final String MODE = envString("CUBE_MODE", "");
  private static final String SIM = envString("CUBE_SIM", "");
  private static final File OUT_DIR = new File(System.getProperty("user.dir"));
  private static final File DATA_DIR = new File(OUT_DIR, "cube_re300_mean_out");

  private static final String REGION = envString("CUBE_REGION", "fluid");
  private static final String BASE_FACE = "cube_back";
  private static final String OUTLET = "outlet";
  private static final double P_REF_SETUP = 0.0; // setup.txt: outlet, Constant, 0.0 Pa (gauge), as cube_re300_quarter
  private static final String[] FORCE_REPORTS = {"cd", "cl", "cy"};

  private static final double RE = 300.0;
  private static final double RE_TOL = 1e-6;
  private static final double T0_NOMINAL = envDouble("CUBE_T0", 725.0);     // t U/D
  private static final double WINDOW_TUD = envDouble("CUBE_WINDOW", 142.0); // 2T, t U/D
  private static final double DT_EXPECTED = envDouble("CUBE_DT", 0.05);     // t U/D, only checked
  private static final int SAVE_EVERY = (int) Math.round(envDouble("CUBE_SAVE_EVERY", 400));

  // Window objects (all created together in run mode).
  private static final String[] MEAN_MONITORS = {"cube_mean_ux", "cube_mean_uy", "cube_mean_uz", "cube_mean_p"};
  private static final String TS_TIME = "cube_ts_tUD";
  private static final String[] TS_FORCES = {"cube_ts_cd", "cube_ts_cl", "cube_ts_cy"};

  private static final double X0_D = 0.5, X1_D = 5.0, DX_D = 0.05;
  // Full domain: y = z = 0 is inside the fluid; offset 0 by default (cube_re300_quarter needed one on the symmetry edge).
  // Assumes a point exactly on a cell face is assigned to one of its cells; set CUBE_LINE_OFFSET_D if not.
  private static final double LINE_OFFSET_D = envDouble("CUBE_LINE_OFFSET_D", 0.0);
  private static final int LINE_RESOLUTION = 450;

  private Simulation sim;
  private double dRef, uRef, rhoRef, dt;

  @Override
  public void execute() {
    try {
      work();
    } catch (Throwable t) {
      String msg = "CUBE ERROR " + t.getClass().getName() + ": " + t.getMessage();
      if (sim != null) {
        sim.println(msg);
      }
      System.out.println(msg);
      System.err.println(msg);
      t.printStackTrace();
      System.out.flush();
      System.err.flush();
      System.exit(1);
    }
  }

  private void work() {
    if (!MODE.equals("run") && !MODE.equals("extract")) {
      throw new RuntimeException(TAG + ": set CUBE_MODE to run | extract (got '" + MODE + "')");
    }
    if (SAVE_EVERY < 1) {
      throw new RuntimeException(TAG + ": CUBE_SAVE_EVERY must be >= 1");
    }
    sim = SIM.isEmpty() ? getActiveSimulation() : new Simulation(new File(SIM).getAbsolutePath());
    sim.println(TAG + ": mode " + MODE + " on " + sim.getPresentationName());
    readParameters();
    checkUnsteadyLaminar();
    ImplicitUnsteadySolver solver =
      (ImplicitUnsteadySolver) sim.getSolverManager().getSolver(ImplicitUnsteadySolver.class);
    dt = solver.getTimeStep().getSIValue();
    double dtTUD = dt * uRef / dRef;
    if (Math.abs(dtTUD - DT_EXPECTED) > 1e-9 * DT_EXPECTED) {
      throw new RuntimeException(TAG + ": time step is " + dtTUD + " t U/D, expected " + DT_EXPECTED
        + " (CUBE_DT); this macro does not change it");
    }
    if (MODE.equals("run")) {
      doRun();
    } else {
      doExtract();
    }
  }

  // ---- reference values (as cube_re300_quarter) -------------------------------------------------------------------

  private void readParameters() {
    dRef = parameter("D").getQuantity().getSIValue();
    uRef = parameter("U").getQuantity().getSIValue();
    rhoRef = parameter("rho").getQuantity().getSIValue();
    double mu = parameter("mu").getQuantity().getSIValue();
    double uFromRe = RE * mu / (rhoRef * dRef);
    sim.println(TAG + ": D " + dRef + " m, rho " + rhoRef + " kg/m3, mu " + mu + " Pa s, U " + uRef + " m/s");
    if (Math.abs(uFromRe - uRef) > RE_TOL * uRef) {
      throw new RuntimeException(TAG + ": Re = rho U D / mu is " + (rhoRef * uRef * dRef / mu) + ", not " + RE);
    }
  }

  private ScalarGlobalParameter parameter(String name) {
    Object o = sim.getGlobalParameterManager().hasObject(name);
    if (!(o instanceof ScalarGlobalParameter)) {
      throw new RuntimeException(TAG + ": no scalar global parameter '" + name + "'");
    }
    return (ScalarGlobalParameter) o;
  }

  private void checkUnsteadyLaminar() {
    PhysicsContinuum physics = null;
    for (Continuum c : sim.getContinuumManager().getObjects()) {
      if (c instanceof PhysicsContinuum) {
        if (physics != null) {
          throw new RuntimeException(TAG + ": more than one physics continuum");
        }
        physics = (PhysicsContinuum) c;
      }
    }
    if (physics == null) {
      throw new RuntimeException(TAG + ": no physics continuum");
    }
    Set<String> models = new TreeSet<String>();
    for (Object m : physics.getModelManager().getObjects()) {
      models.add(m.getClass().getSimpleName()); // ImplicitUnsteadyModel and LaminarModel class names
    }
    if (!models.contains("ImplicitUnsteadyModel") || !models.contains("LaminarModel")) {
      throw new RuntimeException(TAG + ": '" + physics.getPresentationName() + "' is not implicit unsteady "
        + "laminar; models " + models);
    }
  }

  private double timeTUD() {
    return sim.getSolution().getPhysicalTime() * uRef / dRef;
  }

  // ---- run mode ---------------------------------------------------------------------------------------

  private void doRun() {
    double tNow = timeTUD();
    double eps = 1e-6 * DT_EXPECTED;
    if (tNow < T0_NOMINAL - eps) {
      throw new RuntimeException(TAG + ": t U/D = " + tNow + " is before the window start " + T0_NOMINAL
        + "; CUBE_SIM is not the t725 copy");
    }
    int present = presentWindowObjects();
    int total = MEAN_MONITORS.length + 1 + TS_FORCES.length;
    double t0;
    if (present == 0) {
      t0 = tNow;
      if (tNow > T0_NOMINAL + eps) {
        sim.println("CUBE WARNING window shifted: no mean objects in the .sim and t U/D = " + tNow + " > "
          + T0_NOMINAL + "; the mean starts here, window " + tNow + ".." + (tNow + WINDOW_TUD));
      }
      armWindow();
      sim.println(TAG + ": window objects armed at t U/D " + tNow + ", time level "
        + sim.getSimulationIterator().getCurrentTimeLevel());
    } else if (present == total) {
      t0 = resumeStart(tNow);
    } else {
      throw new RuntimeException(TAG + ": only " + present + " of " + total + " window objects (cube_mean_*, "
        + "cube_ts_*) in the .sim; inconsistent copy, start again from a clean copy of the t725 .sim");
    }
    double t1 = t0 + WINDOW_TUD;
    int windowSteps = (int) Math.round(WINDOW_TUD / DT_EXPECTED);
    int remaining = (int) Math.round((t1 - tNow) / DT_EXPECTED);
    sim.println(TAG + ": window " + t0 + ".." + t1 + " t U/D, " + windowSteps + " steps, " + remaining
      + " to run, checkpoint every " + SAVE_EVERY);

    Units s = (Units) sim.getUnitsManager().getObject("s");
    PhysicalTimeStoppingCriterion tmax = (PhysicalTimeStoppingCriterion) sim.getSolverStoppingCriterionManager()
      .getSolverStoppingCriterion("Maximum Physical Time");
    tmax.getMaximumTime().setValueAndUnits((t1 * dRef / uRef) + 0.5 * dt, s);
    StepStoppingCriterion maxSteps = (StepStoppingCriterion) sim.getSolverStoppingCriterionManager()
      .getSolverStoppingCriterion("Maximum Steps");
    maxSteps.setIsUsed(false);

    String savePath = SIM.isEmpty() ? sim.getSessionPath() : new File(SIM).getAbsolutePath();
    SimulationIterator it = sim.getSimulationIterator();
    int done = 0;
    while (done < remaining) {
      int n = Math.min(SAVE_EVERY, remaining - done);
      it.step(n, true);
      done += n;
      sim.saveState(savePath);
      sim.println(TAG + ": checkpoint t U/D " + timeTUD() + ", " + done + "/" + remaining + " steps this session");
    }
    if (remaining <= 0) {
      sim.println(TAG + ": window already complete, nothing to run");
    }
    double tEnd = timeTUD();
    if (Math.abs(tEnd - t1) > 1e-6 * DT_EXPECTED * windowSteps) {
      throw new RuntimeException(TAG + ": ended at t U/D " + tEnd + ", not " + t1);
    }
    int samples = timeSamples().length;
    if (Math.abs(samples - windowSteps) > 1) {
      throw new RuntimeException(TAG + ": " + TS_TIME + " has " + samples + " samples, window has "
        + windowSteps + " steps (tolerance 1)");
    }
    if (samples != windowSteps) {
      sim.println("CUBE WARNING " + TS_TIME + " has " + samples + " samples, window has " + windowSteps
        + " steps; accepted within 1 sample (the first step of the window is not sampled)");
    }
    sim.println("CUBE done window=" + fmt(t0) + ".." + fmt(t1) + " steps=" + samples);
  }

  private int presentWindowObjects() {
    MonitorManager mm = sim.getMonitorManager();
    int n = 0;
    for (String m : MEAN_MONITORS) {
      n += mm.has(m) ? 1 : 0;
    }
    n += mm.has(TS_TIME) ? 1 : 0;
    for (String m : TS_FORCES) {
      n += mm.has(m) ? 1 : 0;
    }
    return n;
  }

  // Window start from the time column: one sample per step since t0, the last at the current t.
  private double resumeStart(double tNow) {
    double[] t = timeSamples();
    if (t.length == 0) {
      sim.println("CUBE RESUME window objects present without samples; window starts at t U/D " + tNow);
      return tNow;
    }
    double t0 = t[0] - DT_EXPECTED;
    int expected = (int) Math.round((tNow - t0) / DT_EXPECTED);
    double tol = 1e-3 * DT_EXPECTED;
    if (t.length != expected || Math.abs(t[t.length - 1] - tNow) > tol) {
      throw new RuntimeException(TAG + ": " + TS_TIME + " has " + t.length + " samples ending at "
        + t[t.length - 1] + ", but " + expected + " steps lie between " + t0 + " and t U/D " + tNow
        + "; a gap or a double count, not resumed");
    }
    for (int i = 1; i < t.length; i++) {
      if (Math.abs(t[i] - t[i - 1] - DT_EXPECTED) > tol) {
        throw new RuntimeException(TAG + ": " + TS_TIME + " samples " + (i - 1) + ", " + i + " are " + t[i - 1]
          + ", " + t[i] + "; not one per step");
      }
    }
    sim.println("CUBE RESUME window from t U/D " + t0 + ": " + t.length + " steps already averaged, mean "
      + "monitors continued as saved (not re-set)");
    return t0;
  }

  // Field means of Ux, Uy, Uz and static pressure, and time-step monitors of t U/D, cd, cl, cy, all from the
  // next time level on, every step.
  private void armWindow() {
    Region region = sim.getRegionManager().getRegion(REGION);
    int start = sim.getSimulationIterator().getCurrentTimeLevel() + 1; // assumes setStart counts time levels
    PrimitiveFieldFunction velocity = (PrimitiveFieldFunction) findFunction("Velocity", true);
    FieldFunction[] sources = {velocity.getComponentFunction(0), velocity.getComponentFunction(1),
      velocity.getComponentFunction(2), pressureFunction()};
    MonitorManager mm = sim.getMonitorManager();
    for (int i = 0; i < MEAN_MONITORS.length; i++) {
      FieldMeanMonitor m = mm.createMonitor(FieldMeanMonitor.class);
      m.setPresentationName(MEAN_MONITORS[i]);
      m.getParts().setObjects(region);
      m.setFieldFunction(sources[i]);
      startAt(m.getStarUpdate(), start);
      sim.println(TAG + ": " + MEAN_MONITORS[i] + " = mean of '" + sources[i].getPresentationName() + "' -> "
        + meanFunctionName(sources[i]));
    }
    ReportManager rm = sim.getReportManager();
    ExpressionReport time;
    if (rm.has(TS_TIME)) {
      time = (ExpressionReport) rm.getReport(TS_TIME);
    } else {
      time = rm.createReport(ExpressionReport.class);
      time.setPresentationName(TS_TIME);
    }
    time.setDefinition("$Time*${U}/${D}");
    timestepMonitor(TS_TIME, time, start);
    for (int i = 0; i < FORCE_REPORTS.length; i++) {
      timestepMonitor(TS_FORCES[i], report(FORCE_REPORTS[i]), start);
    }
  }

  private void startAt(StarUpdate update, int start) {
    update.getUpdateModeOption().setSelected(StarUpdateModeOption.Type.TIMESTEP);
    TimeStepUpdateFrequency f = update.getTimeStepUpdateFrequency();
    f.setTimeSteps(1);
    f.setStart(start);
  }

  private void timestepMonitor(String name, Report r, int start) {
    ReportMonitor m = (ReportMonitor) r.createMonitor();
    m.setPresentationName(name);
    startAt(m.getStarUpdate(), start);
  }

  // ---- extract mode -----------------------------------------------------------------------------------

  private void doExtract() {
    int total = MEAN_MONITORS.length + 1 + TS_FORCES.length;
    if (presentWindowObjects() != total) {
      throw new RuntimeException(TAG + ": the .sim lacks the window objects; run mode first");
    }
    double[] t = timeSamples();
    int windowSteps = (int) Math.round(WINDOW_TUD / DT_EXPECTED);
    if (Math.abs(t.length - windowSteps) > 1) {
      throw new RuntimeException(TAG + ": " + TS_TIME + " has " + t.length + " samples, the window has "
        + windowSteps + " (tolerance 1); run not finished");
    }
    for (int i = 1; i < t.length; i++) {
      if (Math.abs(t[i] - t[i - 1] - DT_EXPECTED) > 1e-3 * DT_EXPECTED) {
        throw new RuntimeException(TAG + ": " + TS_TIME + " samples " + (i - 1) + ", " + i + " are " + t[i - 1]
          + ", " + t[i] + "; not one per step");
      }
    }
    for (String m : MEAN_MONITORS) {
      int c = ((FieldMeanMonitor) sim.getMonitorManager().hasObject(m)).getSampleCount();
      if (c != t.length) {
        throw new RuntimeException(TAG + ": " + m + " has " + c + " samples, " + TS_TIME + " has " + t.length);
      }
    }
    double t0 = t[0] - DT_EXPECTED, t1 = t[t.length - 1];
    if (Math.abs(timeTUD() - t1) > 1e-3 * DT_EXPECTED
      || Math.abs(t1 - t0 - WINDOW_TUD) > DT_EXPECTED * (1 + 1e-3)) {
      throw new RuntimeException(TAG + ": window " + t0 + ".." + t1 + " at t U/D " + timeTUD()
        + " is not a closed " + WINDOW_TUD + " window (tolerance 1 sample)");
    }
    if (t.length != windowSteps) {
      sim.println("CUBE WARNING " + TS_TIME + " has " + t.length + " samples, the window has " + windowSteps
        + "; accepted within 1 sample. Real window of the means: samples at t U/D " + t[0] + ".." + t1);
    }
    sim.println(TAG + ": window " + fmt(t0) + ".." + fmt(t1) + ", " + t.length + " steps");
    sim.println("CUBE real window samples " + t[0] + ".." + t1 + " n=" + t.length + " span=" + (t1 - t[0] + DT_EXPECTED));
    if (!DATA_DIR.isDirectory() && !DATA_DIR.mkdirs()) {
      throw new RuntimeException(TAG + ": cannot create " + DATA_DIR.getName());
    }

    double[] coef = new double[TS_FORCES.length];
    for (int i = 0; i < TS_FORCES.length; i++) {
      double[] y = history(TS_FORCES[i]);
      if (y.length != t.length) {
        throw new RuntimeException(TAG + ": " + TS_FORCES[i] + " has " + y.length + " samples, " + TS_TIME
          + " has " + t.length);
      }
      double s = 0.0;
      for (double v : y) {
        s += v;
      }
      coef[i] = s / y.length; // equal steps: time mean = sample mean
    }

    double pRef = outletPressure();
    FieldFunction ux = findFunction("Velocity", true);
    String uxMean = meanFunctionName(((PrimitiveFieldFunction) ux).getComponentFunction(0));
    String pMean = meanFunctionName(pressureFunction());
    UserFieldFunction uxU = userFunction("cube_ux_mean_U", "${" + uxMean + "}/${U}");
    UserFieldFunction xD = userFunction("cube_x_D", "$$Position[0]/${D}");
    UserFieldFunction cp = userFunction("cube_cp_mean",
      "(${" + pMean + "} - (" + pRef + "))/(0.5*${rho}*${U}*${U})");
    double cpBase = cpBase(cp);

    double[][] raw = centerline(xD, uxU);
    int n = (int) Math.round((X1_D - X0_D) / DX_D);
    StringBuilder csv = new StringBuilder("x_D,Ux_U\n");
    for (int i = 0; i <= n; i++) {
      double x = X0_D + i * DX_D;
      csv.append(String.format(Locale.ROOT, "%.2f,%.8e%n", x, interp(raw, x)));
    }
    writeText("centerline_Ux.csv", csv.toString());

    double lr = reattachment(raw) - X0_D;
    writeText("coeffs.csv", "cd,cl,cy,Lr_D,cp_base,p_ref_Pa\n"
      + String.format(Locale.ROOT, "%.8e,%.8e,%.8e,%.6f,%.8e,%.6f%n", coef[0], coef[1], coef[2], lr, cpBase, pRef));
    sim.println("CUBE window=" + fmt(t0) + ".." + fmt(t1) + " cd=" + coef[0] + " cl=" + coef[1] + " cy=" + coef[2]
      + " Lr_D=" + lr + " cp_base=" + cpBase + " p_ref=" + pRef + " Pa -> " + DATA_DIR.getName()
      + "/coeffs.csv, centerline_Ux.csv");
  }

  // Area average of the mean cp on the base face (report created here, not saved).
  private double cpBase(FieldFunction cp) {
    Boundary base = sim.getRegionManager().getRegion(REGION).getBoundaryManager().getBoundary(BASE_FACE);
    AreaAverageReport r = sim.getReportManager().createReport(AreaAverageReport.class);
    r.setPresentationName("cube_cp_base_mean");
    r.setFieldFunction(cp);
    r.getParts().setQuery(null);
    r.getParts().setObjects(base);
    return r.monitoredValue(); // monitoredValue on a report without monitor
  }

  // p_ref = constant static pressure of the outlet (as cube_re300_quarter), gauge on the field the mean is taken of.
  private double outletPressure() {
    Boundary outlet = sim.getRegionManager().getRegion(REGION).getBoundaryManager().getBoundary(OUTLET);
    StaticPressureProfile pressure = outlet.getValues().get(StaticPressureProfile.class);
    if (!(pressure.getMethod() instanceof ConstantScalarProfileMethod)) {
      throw new RuntimeException(TAG + ": outlet static pressure is " + pressure.getMethod().getClass().getName()
        + ", not constant; no single p_ref");
    }
    double pRef = pressure.getMethod(ConstantScalarProfileMethod.class).getQuantity().getSIValue();
    if (Math.abs(pRef - P_REF_SETUP) > 1e-9 * Math.max(1.0, Math.abs(P_REF_SETUP))) {
      throw new RuntimeException(TAG + ": outlet static pressure is " + pRef + " Pa, setup.txt says "
        + P_REF_SETUP + " Pa");
    }
    sim.println(TAG + ": p_ref = outlet static pressure " + pRef + " Pa (gauge, field StaticPressure)");
    return pRef;
  }

  // Raw mean Ux/U along y = z = LINE_OFFSET_D, x/D X0_D..X1_D, sorted: [i][0] = x/D, [i][1] = Ux/U.
  private double[][] centerline(FieldFunction xD, FieldFunction uxU) {
    double e = LINE_OFFSET_D * dRef;
    Region region = sim.getRegionManager().getRegion(REGION);
    LinePart line = sim.getPartManager().createLinePart(new NeoObjectVector(new Object[] {region}),
      new DoubleVector(new double[] {X0_D * dRef, e, e}), new DoubleVector(new double[] {X1_D * dRef, e, e}),
      LINE_RESOLUTION);
    line.setPresentationName("cube_centerline_mean");
    XyzInternalTable t = (XyzInternalTable) sim.getTableManager().create("star.common.XyzInternalTable");
    t.setPresentationName("cube_centerline_mean_tbl");
    t.setFieldFunctions(new ArrayList<FieldFunction>(Arrays.asList(xD, uxU)));
    t.getParts().setQuery(null);
    t.getParts().setObjects(line);
    t.setRepresentation(sim.getRepresentationManager().getDefaultFvRepresentation());
    t.extract();
    File tmp = new File(DATA_DIR, "centerline_raw.csv");
    t.export(tmp.getPath(), ",");

    String hx = xD.getPresentationName(), hu = uxU.getPresentationName();
    List<double[]> rows = new ArrayList<double[]>();
    try {
      BufferedReader r = new BufferedReader(new FileReader(tmp));
      String[] head = r.readLine().split(",");
      int ix = -1, iu = -1;
      for (int i = 0; i < head.length; i++) {
        String h = head[i].replace("\"", "").trim();
        if (h.startsWith(hx)) ix = i;
        if (h.startsWith(hu)) iu = i;
      }
      if (ix < 0 || iu < 0) {
        r.close();
        throw new RuntimeException(TAG + ": table header has no " + hx + " / " + hu + ": " + Arrays.asList(head));
      }
      for (String s = r.readLine(); s != null; s = r.readLine()) {
        String[] c = s.split(",");
        if (c.length > Math.max(ix, iu)) {
          rows.add(new double[] {Double.parseDouble(c[ix].trim()), Double.parseDouble(c[iu].trim())});
        }
      }
      r.close();
    } catch (IOException ex) {
      throw new RuntimeException(ex);
    }
    if (!tmp.delete()) {
      throw new RuntimeException(TAG + ": cannot delete " + tmp.getName());
    }
    if (rows.size() < LINE_RESOLUTION / 2) {
      throw new RuntimeException(TAG + ": centerline table has " + rows.size() + " rows for "
        + (LINE_RESOLUTION + 1) + " points");
    }
    Collections.sort(rows, new Comparator<double[]>() {
      public int compare(double[] a, double[] b) {
        return Double.compare(a[0], b[0]);
      }
    });
    if (rows.get(0)[0] > X0_D) {
      rows.add(0, new double[] {X0_D, 0.0}); // no-slip on the base face
    }
    sim.println(TAG + ": centerline " + rows.size() + " rows, x/D [" + rows.get(0)[0] + ", "
      + rows.get(rows.size() - 1)[0] + "]");
    return rows.toArray(new double[0][]);
  }

  private double interp(double[][] r, double x) {
    if (x < r[0][0] - 1e-9 || x > r[r.length - 1][0] + 1e-9) {
      throw new RuntimeException(TAG + ": x/D " + x + " outside the sampled line [" + r[0][0] + ", "
        + r[r.length - 1][0] + "]");
    }
    for (int i = 1; i < r.length; i++) {
      if (x <= r[i][0] + 1e-9) {
        double w = (r[i][0] - r[i - 1][0]) > 0.0 ? (x - r[i - 1][0]) / (r[i][0] - r[i - 1][0]) : 1.0;
        return r[i - 1][1] + Math.max(0.0, Math.min(1.0, w)) * (r[i][1] - r[i - 1][1]);
      }
    }
    return r[r.length - 1][1];
  }

  // x/D of the first change of mean Ux/U from negative to non-negative downstream of the base.
  private double reattachment(double[][] r) {
    boolean reversed = false;
    for (int i = 1; i < r.length; i++) {
      if (r[i][1] < 0.0) {
        reversed = true;
      } else if (reversed && r[i - 1][1] < 0.0) {
        return r[i - 1][0] - r[i - 1][1] * (r[i][0] - r[i - 1][0]) / (r[i][1] - r[i - 1][1]);
      }
    }
    throw new RuntimeException(TAG + ": no reattachment on the mean centerline (reversed flow seen: " + reversed
      + "); centerline_Ux.csv is written");
  }

  // ---- helpers ----------------------------------------------------------------------------------------

  private double[] timeSamples() {
    return history(TS_TIME);
  }

  private double[] history(String monitor) {
    Object o = sim.getMonitorManager().hasObject(monitor);
    if (!(o instanceof PlotableMonitor)) {
      throw new RuntimeException(TAG + ": no plotable monitor '" + monitor + "'");
    }
    return ((PlotableMonitor) o).getAllYValues();
  }

  // Static pressure: function name StaticPressure (the one cube_re300_quarter's cp is built on), else Pressure (t8).
  private FieldFunction pressureFunction() {
    FieldFunction f = findFunction("StaticPressure", false);
    if (f == null) {
      f = findFunction("Pressure", true); // the function name differs between versions
    }
    return f;
  }

  // Function name of the field function a mean monitor generates: presentation "Mean of " + source's.
  private String meanFunctionName(FieldFunction src) {
    for (FieldFunction ff : sim.getFieldFunctionManager().getObjects()) {
      if (!(ff instanceof UserFieldFunction) && ff.getPresentationName().equals("Mean of " + src.getPresentationName())) {
        return ff.getFunctionName();
      }
    }
    StringBuilder sb = new StringBuilder();
    for (FieldFunction ff : sim.getFieldFunctionManager().getObjects()) {
      if (ff.getPresentationName().contains("Mean")) {
        sb.append(" '").append(ff.getPresentationName()).append("' = ").append(ff.getFunctionName());
      }
    }
    throw new RuntimeException(TAG + ": no mean field function for '" + src.getPresentationName()
      + "'; candidates:" + sb);
  }

  // getFunction(<missing>) returns a placeholder on 2606, not null: search by function name.
  private FieldFunction findFunction(String functionName, boolean required) {
    for (FieldFunction ff : sim.getFieldFunctionManager().getObjects()) {
      if (functionName.equals(ff.getFunctionName())) {
        return ff;
      }
    }
    if (required) {
      throw new RuntimeException(TAG + ": no field function '" + functionName + "'");
    }
    return null;
  }

  private UserFieldFunction userFunction(String name, String definition) {
    FieldFunction existing = findFunction(name, false);
    UserFieldFunction ff;
    if (existing instanceof UserFieldFunction) {
      ff = (UserFieldFunction) existing;
    } else {
      ff = sim.getFieldFunctionManager().createFieldFunction();
      ff.setPresentationName(name);
      ff.setFunctionName(name);
    }
    ff.getTypeOption().setSelected(FieldFunctionTypeOption.Type.SCALAR);
    ff.setDefinition(definition);
    sim.println(TAG + ": " + name + " = " + definition);
    return ff;
  }

  private Report report(String name) {
    Object o = sim.getReportManager().hasObject(name);
    if (!(o instanceof Report)) {
      throw new RuntimeException(TAG + ": no report '" + name + "'");
    }
    return (Report) o;
  }

  private void writeText(String name, String s) {
    try {
      Writer w = new OutputStreamWriter(new FileOutputStream(new File(DATA_DIR, name)), "UTF-8");
      w.write(s);
      w.close();
    } catch (IOException e) {
      throw new RuntimeException(e);
    }
  }

  private static String fmt(double v) {
    return String.format(Locale.ROOT, "%.2f", v);
  }

  private static double envDouble(String name, double dflt) {
    String v = envString(name, "");
    return v.isEmpty() ? dflt : Double.parseDouble(v);
  }

  private static String envString(String name, String dflt) {
    String v = System.getenv(name);
    return (v == null || v.trim().isEmpty()) ? dflt : v.trim();
  }
}
