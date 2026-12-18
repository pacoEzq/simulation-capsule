// cube_re300_half.java -- planar branch, steady base flow, cube at Re 300, half domain z >= 0 (y complete,
// -ymax..ymax), one symmetry plane z = 0. Derived from cube_re300_quarter.java with the least changes.
// Three modes, chosen with CUBE_MODE; every mode opens CUBE_SIM (or the active .sim when CUBE_SIM is unset):
//   mesh     on the full-domain case (capsule_cube_re0300): block [x of domain_box] x [-ymax, ymax] x [0, zmax]
//            minus the cube part -> fluid_h, remeshed with the case's own operation mesh_cube (base size,
//            prism layers and custom controls untouched: remeshed, not cropped). The boundaries of the case
//            are kept with their types and conditions and re-pointed at the half's faces; lateral_zminus
//            (symmetry plane) becomes the plane z = 0, renamed symmetry_z0; lateral_yminus stays where it is.
//            Only the cube face at z < 0 (cube_bottom) is removed; cube_left and cube_right stay. Every force
//            coefficient report gets A = D^2/2, so cd is comparable with the full body. Saves CUBE_OUT in
//            user.dir; the base .sim is never saved over.
//   run      steady laminar iterations in chunks until the residuals stall and |max - min| of cd over the
//            last 500 iterations is under 1e-5; saves the .sim under its own name in user.dir. Creates
//            nothing. Not converged by MAX_ITER: saved, then the macro exits with status 1. An oscillating
//            run is only reported (cd range and residual decades in the CUBE line); no SFD here.
//   extract  re-checks that criterion on the saved monitor histories, then writes in user.dir/cube_re300_half_out:
//            coeffs.csv (cd, cl, cy, Lr_D, cp_base, p_ref_Pa) and centerline_Ux.csv (x_D, Ux_U for x/D = 0.5..5,
//            step 0.05, on the line y = 0, z = 1e-3 D). Does not save the .sim.
// cy (direction y, in the symmetry plane) is the whole lateral force on the half body, not a partial
// integral: with A = D^2/2 it is the full body's cy, free to leave zero because nothing imposes y symmetry.
// It is the key measure of this branch. cl (direction z, normal to the plane) is a partial integral, zero on
// the full body by symmetry: reported, not compared. Report directions are checked.
// Launch: CUBE_MODE=mesh CUBE_SIM=<case .sim> starccm+ -batch cube_re300_half.java
// Any exception is printed as "CUBE ERROR <class>: <message>" and the macro leaves with status 1.
package macro;

import java.io.*;
import java.util.*;
import star.base.neo.*;
import star.base.report.*;
import star.common.*;
import star.flow.*;
import star.meshing.*;
import star.vis.*;

public class cube_re300_half extends StarMacro {

  private static final String TAG = "cube_re300_half";
  private static final String MODE = envString("CUBE_MODE", "");
  private static final String SIM = envString("CUBE_SIM", "");
  // CUBE_FULL=1: extract mode on the full-domain case (the steady run on mesh M), force reports on A = D^2.
  private static final boolean FULL = envString("CUBE_FULL", "").equals("1");
  // CUBE_ACCEPT_NOT_CONVERGED=1: extract a solution that fails the criterion as it is, with a warning; coeffs.csv
  // then gets the columns converged (0), cd_range500 and cd_mean500.
  private static final boolean ACCEPT_NC = envString("CUBE_ACCEPT_NOT_CONVERGED", "").equals("1");
  private static final File OUT_DIR = new File(System.getProperty("user.dir"));
  private static final String OUT_SIM = envString("CUBE_OUT", "cube_re0300_h.sim");
  private static final File DATA_DIR = new File(OUT_DIR, "cube_re300_half_out");

  private static final String CUBE_PART = envString("CUBE_CUBE_PART", "cube_solid");
  private static final String DOMAIN_PART = envString("CUBE_DOMAIN_PART", "domain_box");
  private static final String OLD_FLUID_PART = envString("CUBE_FLUID_PART", "fluid");
  private static final String REGION = envString("CUBE_REGION", "fluid");
  private static final String MESH_OP = envString("CUBE_MESHOP", "mesh_cube");

  private static final String BLOCK_PART = "cube_h_block";
  private static final String SUBTRACT_OP = "cube_h_subtract";
  private static final String FLUID_PART = "fluid_h";

  // Boundaries of the case (setup.txt of capsule_cube_re0300) and what each becomes on the half.
  private static final String[] CUBE_FACES =
    {"cube_back", "cube_bottom", "cube_front", "cube_left", "cube_right", "cube_top"};
  private static final String BASE_FACE = "cube_back"; // the cp_base face, must be the cube's x max
  private static final String SYM_Z0 = "symmetry_z0";
  // Domain faces by axis and side ("x-" = x min): old boundary name -> new boundary name.
  private static final String[][] DOMAIN_FACES = {
    {"x-", "inlet", "inlet"}, {"x+", "outlet", "outlet"},
    {"y-", "lateral_yminus", "lateral_yminus"}, {"y+", "lateral_yplus", "lateral_yplus"},
    {"z-", "lateral_zminus", SYM_Z0}, {"z+", "lateral_zplus", "lateral_zplus"}};

  private static final String[] FORCE_REPORTS = {"cd", "cl", "cy"};
  private static final int[] FORCE_AXES = {0, 2, 1}; // dominant direction of each report: x, z, y
  private static final String CP_BASE_REPORT = "cp_base"; // area average of cp on cube_back
  private static final String CD_MONITOR = "cd_monitor";
  private static final String[] RESIDUALS = {"Continuity", "X-momentum", "Y-momentum", "Z-momentum"};

  private static final double RE = 300.0;
  private static final double RE_TOL = 1e-6;
  // Pressure (StaticPressure) is gauge with respect to the continuum's Reference Pressure (101325 Pa), so the
  // p_ref of cp_base = (p - p_ref)/(0.5 rho U^2) is the outlet's static pressure on that same field: 0 Pa in
  // setup.txt (outlet, Constant, 0.0 Pa). Extract mode reads it back from the outlet and stops if it differs;
  // 101325 Pa would only be right with AbsolutePressure, which this macro does not use.
  private static final String OUTLET = "outlet";
  private static final double P_REF_SETUP = 0.0;
  private static final String CP_FUNCTION = "cp"; // field function averaged by the cp_base report

  private static final int CHUNK = 100;
  private static final int WINDOW = 500;       // iterations, cd monitor sampled every iteration
  private static final int MAX_ITER = 15000;   // the case's Maximum Steps
  private static final double TOL_CD = 1e-5;   // |max - min| of cd over WINDOW
  // A residual has stalled when the mean of its last STALL_BLOCK samples differs from the mean of the first
  // STALL_BLOCK samples of the window by less than STALL_DECADES decades (CUBE_STALL_DECADES, default 0.1).
  // Both values are a choice, not taken from a validated run.
  private static final int STALL_BLOCK = 100;
  private static final double STALL_DECADES = envDouble("CUBE_STALL_DECADES", 0.1);

  private static final double X0_D = 0.5, X1_D = 5.0, DX_D = 0.05;
  // The line y = 0, z = 0 lies on the symmetry plane z = 0; sampled this far inside (in D, z only) so that its
  // points fall in cells; y = 0 is interior here; whether the table keeps points exactly on the plane was not checked.
  private static final double EDGE_OFFSET_D = 1e-3;
  private static final int LINE_RESOLUTION = 450; // x/D step 0.01 on the raw line

  private static final double FACE_FLAT_TOLERANCE = 1e-6;
  private static final double FACE_SPLIT_ANGLE = 89.0;
  private static final long M_CELLS = 501860L;
  // Half of M's domain with M's sizes should land near half of M's count; outside this band the macro only
  // warns. The band was chosen by scaling the quarter case's, not from a run.
  private static final double MIN_CELL_FRACTION = 0.35, MAX_CELL_FRACTION = 0.70;

  private Simulation sim;
  private double dRef, uRef, rhoRef;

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
    if (!MODE.equals("mesh") && !MODE.equals("run") && !MODE.equals("extract")) {
      throw new RuntimeException(TAG + ": set CUBE_MODE to mesh | run | extract (got '" + MODE + "')");
    }
    if (!SIM.isEmpty()) {
      sim = new Simulation(new File(SIM).getAbsolutePath());
    } else if (MODE.equals("mesh")) {
      throw new RuntimeException(TAG + ": mesh mode needs CUBE_SIM, the full-domain case; it is never saved over");
    } else {
      sim = getActiveSimulation();
    }
    sim.println(TAG + ": mode " + MODE + " on " + sim.getPresentationName());
    readParameters();
    checkSteadyLaminar();
    if (MODE.equals("mesh")) {
      doMesh();
    } else if (MODE.equals("run")) {
      doRun();
    } else {
      doExtract();
    }
  }

  // ---- reference values -------------------------------------------------------------------------------

  // D, U, rho from the global parameters; mu is ${rho}*${U}*${D}/${Re}, so U deduced from Re 300,
  // U = Re mu / (rho D), must equal the parameter U.
  private void readParameters() {
    dRef = parameter("D").getQuantity().getSIValue();
    uRef = parameter("U").getQuantity().getSIValue();
    rhoRef = parameter("rho").getQuantity().getSIValue();
    double mu = parameter("mu").getQuantity().getSIValue();
    double uFromRe = RE * mu / (rhoRef * dRef);
    sim.println(TAG + ": D " + dRef + " m, rho " + rhoRef + " kg/m3, mu " + mu + " Pa s, U from Re " + RE
      + " = " + uFromRe + " m/s, parameter U " + uRef + " m/s");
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

  private void checkSteadyLaminar() {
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
      models.add(m.getClass().getSimpleName()); // SteadyModel and LaminarModel are the class names
    }
    if (!models.contains("SteadyModel") || !models.contains("LaminarModel")) {
      throw new RuntimeException(TAG + ": '" + physics.getPresentationName() + "' is not steady laminar; models "
        + models);
    }
  }

  // ---- mesh mode --------------------------------------------------------------------------------------

  private void doMesh() {
    if (new File(SIM).getName().equals(OUT_SIM)) {
      throw new RuntimeException(TAG + ": CUBE_OUT equals the base .sim name; the base is never saved over");
    }
    sim.clearSolution();
    checkFreeNames();
    Region region = sim.getRegionManager().getRegion(REGION);
    BoundaryManager bm = region.getBoundaryManager();
    for (String b : allOldBoundaries()) {
      if (bm.hasObject(b) == null) {
        throw new RuntimeException(TAG + ": region '" + REGION + "' has no boundary '" + b + "'; boundaries:"
          + names(bm.getObjects()));
      }
    }

    MeshPart cube = (MeshPart) part(CUBE_PART);
    MeshPart domain = (MeshPart) part(DOMAIN_PART);
    GeometryPart oldFluid = part(OLD_FLUID_PART);
    Map<String, List<String>> controlSurfaces = readControls();

    double[] clo = new double[3], chi = new double[3], dlo = new double[3], dhi = new double[3];
    partExtents(cube, clo, chi);
    partExtents(domain, dlo, dhi);
    double size = Math.max(dhi[0] - dlo[0], Math.max(dhi[1] - dlo[1], dhi[2] - dlo[2]));
    double tol = FACE_FLAT_TOLERANCE * size;
    for (int a = 1; a < 3; a++) {
      if (Math.abs(clo[a] + chi[a]) > tol || Math.abs(dlo[a] + dhi[a]) > tol) {
        throw new RuntimeException(TAG + ": cube [" + clo[a] + ", " + chi[a] + "] or domain [" + dlo[a] + ", "
          + dhi[a] + "] m is not symmetric about " + "xyz".charAt(a) + " = 0; the half would not be the case");
      }
    }
    sim.println(TAG + ": cube x [" + clo[0] + ", " + chi[0] + "] m, base at x/D " + (chi[0] / dRef)
      + "; domain x [" + dlo[0] + ", " + dhi[0] + "] y,z half-width " + dhi[1] + ", " + dhi[2] + " m");

    nameCubeFaces(cube, oldFluid, region, clo, chi, tol);
    // Cube faces by side; only the one at z min vanishes in the half.
    Map<String, String> cubeSide = sides(cube, new ArrayList<PartSurface>(cube.getPartSurfaces()), clo, chi, tol);
    if (!cubeSide.keySet().equals(new TreeSet<String>(Arrays.asList(CUBE_FACES)))) {
      throw new RuntimeException(TAG + ": surfaces of '" + CUBE_PART + "' " + cubeSide.keySet()
        + " are not the case's cube faces " + Arrays.asList(CUBE_FACES));
    }
    if (!"x+".equals(cubeSide.get(BASE_FACE))) {
      throw new RuntimeException(TAG + ": '" + BASE_FACE + "' is on side " + cubeSide.get(BASE_FACE)
        + " of the cube, not x+ (the base)");
    }
    Set<String> cubeKept = new TreeSet<String>(), cubeGone = new TreeSet<String>();
    for (Map.Entry<String, String> e : cubeSide.entrySet()) {
      (e.getValue().equals("z-") ? cubeGone : cubeKept).add(e.getKey());
    }
    sim.println(TAG + ": cube faces " + cubeSide + "; kept " + cubeKept + ", vanishing " + cubeGone);

    MeshPart block = halfBlock(dlo, dhi, tol);
    SubtractPartsOperation subtract = (SubtractPartsOperation) sim.get(MeshOperationManager.class)
      .createSubtractPartsOperation(new ArrayList<GeometryPart>(Arrays.<GeometryPart>asList(block, cube)));
    subtract.setPresentationName(SUBTRACT_OP);
    subtract.getTargetPartManager().setQuery(null);
    subtract.getTargetPartManager().setObjects(block);
    subtract.execute();
    SimulationPartManager parts = sim.get(SimulationPartManager.class);
    if (parts.hasObject(SUBTRACT_OP) == null) {
      throw new RuntimeException(TAG + ": " + SUBTRACT_OP + " left no part '" + SUBTRACT_OP + "'; parts:"
        + names(parts.getObjects()));
    }
    MeshOperationPart fluid = (MeshOperationPart) parts.getPart(SUBTRACT_OP);
    fluid.setPresentationName(FLUID_PART);

    // New surfaces by target boundary (leaf name: the Subtract may prefix the input part name).
    Map<String, String> oldToNew = new LinkedHashMap<String, String>();
    for (String[] f : DOMAIN_FACES) {
      oldToNew.put(f[1], f[2]);
    }
    for (String c : cubeKept) {
      oldToNew.put(c, c);
    }
    Map<String, List<PartSurface>> target = new LinkedHashMap<String, List<PartSurface>>();
    for (String t : oldToNew.values()) {
      target.put(t, new ArrayList<PartSurface>());
    }
    for (PartSurface ps : fluid.getPartSurfaces()) {
      List<PartSurface> l = target.get(leaf(ps.getPresentationName()));
      if (l == null) {
        throw new RuntimeException(TAG + ": surface '" + ps.getPresentationName() + "' of " + FLUID_PART
          + " is none of " + target.keySet() + surfaceDump(block, cube, fluid));
      }
      l.add(ps);
    }
    for (Map.Entry<String, List<PartSurface>> e : target.entrySet()) {
      if (e.getValue().isEmpty()) {
        throw new RuntimeException(TAG + ": no surface of " + FLUID_PART + " for '" + e.getKey() + "'"
          + surfaceDump(block, cube, fluid));
      }
    }
    sim.println(TAG + ": surfaces after " + SUBTRACT_OP + surfaceDump(block, cube, fluid));

    assignRegion(region, oldFluid, fluid, oldToNew, target, cubeKept, cubeGone);
    AutoMeshOperation mesh = repointControls(controlSurfaces, oldToNew, target);
    moveSubtractBefore(subtract, mesh);
    setMeshInput(mesh);

    mesh.execute();
    long cells = ((FvRepresentation) sim.getRepresentationManager().getDefaultFvRepresentation()).getCellCount();
    double ratio = (double) cells / M_CELLS;
    sim.println("CUBE cells=" + cells + " ratio_to_M=" + ratio);
    if (cells <= 0) {
      throw new RuntimeException(TAG + ": " + MESH_OP + " produced no cells");
    }
    if (ratio < MIN_CELL_FRACTION || ratio > MAX_CELL_FRACTION) {
      sim.println("CUBE WARNING cells=" + cells + " is " + ratio + " of M's " + M_CELLS + ", outside ["
        + MIN_CELL_FRACTION + ", " + MAX_CELL_FRACTION + "] expected for half of M's domain");
    }
    File out = new File(OUT_DIR, OUT_SIM);
    sim.saveState(out.getAbsolutePath());
    sim.println(TAG + ": saved " + out.getName());
  }

  private List<String> allOldBoundaries() {
    List<String> all = new ArrayList<String>(Arrays.asList(CUBE_FACES));
    for (String[] f : DOMAIN_FACES) {
      all.add(f[1]);
    }
    return all;
  }

  private void checkFreeNames() {
    SimulationPartManager parts = sim.get(SimulationPartManager.class);
    for (String n : new String[] {BLOCK_PART, SUBTRACT_OP, FLUID_PART}) {
      if (parts.hasObject(n) != null) {
        throw new RuntimeException(TAG + ": part '" + n + "' already exists; run on the full-domain case");
      }
    }
    if (sim.get(MeshOperationManager.class).hasObject(SUBTRACT_OP) != null) {
      throw new RuntimeException(TAG + ": operation '" + SUBTRACT_OP + "' already exists");
    }
  }

  // Block [domain x] x [ymin, ymax] x [0, zmax], its six faces split and named after the boundary each goes to.
  private MeshPart halfBlock(double[] dlo, double[] dhi, double tol) {
    SimpleBlockPart block = sim.get(MeshPartFactory.class).createNewBlockPart(sim.getGeometryPartManager());
    block.setCorners(new DoubleVector(new double[] {dlo[0], dlo[1], 0.0}),
      new DoubleVector(new double[] {dhi[0], dhi[1], dhi[2]}));
    block.setPresentationName(BLOCK_PART);
    block.setDoNotRetessellate(false);
    if (block.getPartSurfaceManager().getPartSurfaces().isEmpty()) {
      block.rebuildSimpleShapePart();
    }
    if (block.getPartSurfaceManager().getPartSurfaces().isEmpty()) {
      block.tessellate();
    }
    PartSurfaceManager mgr = block.getPartSurfaceManager();
    List<PartSurface> faces = new ArrayList<PartSurface>(mgr.getPartSurfaces());
    if (faces.size() < 6) {
      mgr.splitPartSurfacesByAngle(faces, 89.0);
      faces = new ArrayList<PartSurface>(mgr.getPartSurfaces());
    }
    if (faces.size() != 6) {
      throw new RuntimeException(TAG + ": '" + BLOCK_PART + "' has " + faces.size() + " surfaces, expected 6:"
        + names(faces));
    }
    double[] lo = {dlo[0], dlo[1], 0.0};
    Map<String, String> side = sides(block, faces, lo, dhi, tol);
    Map<String, String> bySide = new HashMap<String, String>();
    for (String[] f : DOMAIN_FACES) {
      bySide.put(f[0], f[2]);
    }
    Map<String, PartSurface> byName = new HashMap<String, PartSurface>();
    for (PartSurface ps : faces) {
      byName.put(ps.getPresentationName(), ps);
    }
    for (Map.Entry<String, String> e : side.entrySet()) {
      byName.get(e.getKey()).setPresentationName(bySide.get(e.getValue()));
    }
    sim.println(TAG + ": " + BLOCK_PART + " x [" + dlo[0] + ", " + dhi[0] + "] y [" + dlo[1] + ", " + dhi[1] + "] z [0, "
      + dhi[2] + "] m, faces:" + names(mgr.getPartSurfaces()));
    return block;
  }

  // The base case keeps the cube as one surface ("Block Surface"), so its six faces have no names of their own.
  // Splits it by FACE_SPLIT_ANGLE and names each face after the case's
  // boundary cube_* that lies on the same side of the cube, read from that boundary's surface in the old fluid
  // part. A cube that already carries several surfaces is left as it is (sides() then checks it).
  private void nameCubeFaces(MeshPart cube, GeometryPart oldFluid, Region region, double[] clo, double[] chi,
                             double tol) {
    List<PartSurface> before = new ArrayList<PartSurface>(cube.getPartSurfaces());
    if (before.size() != 1) {
      return;
    }
    BoundaryManager bm = region.getBoundaryManager();
    Map<String, String> nameBySide = new TreeMap<String, String>();
    for (String c : CUBE_FACES) {
      List<PartSurface> on = new ArrayList<PartSurface>(bm.getBoundary(c).getPartSurfaceGroup().getObjects());
      if (on.size() != 1) {
        throw new RuntimeException(TAG + ": boundary '" + c + "' sits on " + on.size() + " surfaces of '"
          + OLD_FLUID_PART + "', expected 1:" + names(on));
      }
      String side = sides(oldFluid, on, clo, chi, tol).values().iterator().next();
      if (nameBySide.put(side, c) != null) {
        throw new RuntimeException(TAG + ": two cube boundaries on side " + side + " of the cube");
      }
    }
    PartSurfaceManager mgr = cube.getPartSurfaceManager();
    mgr.splitPartSurfacesByAngle(before, FACE_SPLIT_ANGLE);
    List<PartSurface> after = new ArrayList<PartSurface>(cube.getPartSurfaces());
    if (after.size() != CUBE_FACES.length) {
      throw new RuntimeException(TAG + ": splitting '" + CUBE_PART + "' by " + FACE_SPLIT_ANGLE + " deg gave "
        + after.size() + " surfaces, expected " + CUBE_FACES.length + ":" + names(after));
    }
    List<String> newNames = new ArrayList<String>();
    for (PartSurface face : after) {
      List<PartSurface> one = new ArrayList<PartSurface>();
      one.add(face);
      String side = sides(cube, one, clo, chi, tol).values().iterator().next();
      String name = nameBySide.get(side);
      if (name == null || newNames.contains(name)) {
        throw new RuntimeException(TAG + ": face '" + face.getPresentationName() + "' of '" + CUBE_PART
          + "' on side " + side + " has no free case boundary; sides " + nameBySide);
      }
      newNames.add(name);
    }
    for (int i = 0; i < after.size(); i++) {
      after.get(i).setPresentationName(newNames.get(i));
    }
    sim.println(TAG + ": '" + CUBE_PART + "' was one surface; split and named " + newNames + " from " + nameBySide);
  }

  // Side ("x-", "y+", ...) of every face of a box-like part whose extents are lo..hi; every face must be flat
  // on one axis at lo or hi of that axis, and every side must be taken once. Surface name -> side.
  private Map<String, String> sides(GeometryPart p, List<PartSurface> faces, double[] lo, double[] hi, double tol) {
    double[][] fl = new double[faces.size()][3], fh = new double[faces.size()][3];
    faceExtents(p, faces, fl, fh);
    Map<String, String> out = new TreeMap<String, String>();
    Set<String> taken = new HashSet<String>();
    for (int i = 0; i < faces.size(); i++) {
      String s = null;
      for (int a = 0; a < 3 && s == null; a++) {
        if (fh[i][a] - fl[i][a] < tol) {
          double c = 0.5 * (fl[i][a] + fh[i][a]);
          if (Math.abs(c - lo[a]) < tol) {
            s = "xyz".charAt(a) + "-";
          } else if (Math.abs(c - hi[a]) < tol) {
            s = "xyz".charAt(a) + "+";
          }
        }
      }
      String n = faces.get(i).getPresentationName();
      if (s == null || !taken.add(s)) {
        throw new RuntimeException(TAG + ": face '" + n + "' of '" + p.getPresentationName() + "' is not a single "
          + "flat side of the box (side " + s + ", already taken " + taken + ")");
      }
      out.put(n, s);
    }
    return out;
  }

  // Region swap, but the case's boundaries are kept (types and conditions with them) and
  // re-pointed: inlet, outlet, lateral_yminus, lateral_yplus, lateral_zplus and the kept cube faces on their
  // half faces, lateral_zminus renamed and put on z = 0. The vanishing cube face is dropped from every report
  // first, then removed.
  private void assignRegion(Region region, GeometryPart oldFluid, GeometryPart fluid, Map<String, String> oldToNew,
                            Map<String, List<PartSurface>> target, Set<String> cubeKept, Set<String> cubeGone) {
    Collection<?> inRegion = region.getPartGroup().getObjects();
    if (inRegion.size() != 1 || !inRegion.contains(oldFluid)) {
      throw new RuntimeException(TAG + ": region '" + REGION + "' should hold only part '" + OLD_FLUID_PART
        + "'; holds:" + names(inRegion));
    }
    region.getPartGroup().setQuery(null);
    region.getPartGroup().setObjects(oldFluid, fluid);
    BoundaryManager bm = region.getBoundaryManager();
    for (Map.Entry<String, String> e : oldToNew.entrySet()) {
      Boundary b = bm.getBoundary(e.getKey());
      String type = b.getBoundaryType().getClass().getSimpleName();
      if (!e.getKey().equals(e.getValue())) {
        if (!type.contains("Symmetry")) {
          throw new RuntimeException(TAG + ": boundary '" + e.getKey() + "' is " + type + ", not a symmetry plane");
        }
        b.setPresentationName(e.getValue());
      }
      b.getPartSurfaceGroup().setQuery(null);
      b.getPartSurfaceGroup().setObjects(target.get(e.getValue()).toArray(new PartSurface[0]));
      sim.println(TAG + ": boundary '" + e.getKey() + "' (" + type + ") -> '" + b.getPresentationName() + "' on "
        + names(target.get(e.getValue())));
    }

    List<Boundary> gone = new ArrayList<Boundary>();
    for (String g : cubeGone) {
      gone.add(bm.getBoundary(g));
    }
    List<Boundary> cubeNew = new ArrayList<Boundary>();
    for (String c : cubeKept) {
      cubeNew.add(bm.getBoundary(c));
    }
    double area = 0.5 * dRef * dRef;
    Units m2 = (Units) sim.getUnitsManager().getObject("m^2");
    Units kgm3 = (Units) sim.getUnitsManager().getObject("kg/m^3");
    Units mps = (Units) sim.getUnitsManager().getObject("m/s");
    for (Report r : sim.getReportManager().getObjects()) {
      if (r instanceof ForceCoefficientReport) {
        ForceCoefficientReport f = (ForceCoefficientReport) r;
        f.getReferenceArea().setValueAndUnits(area, m2);
        f.getReferenceDensity().setValueAndUnits(rhoRef, kgm3);
        f.getReferenceVelocity().setValueAndUnits(uRef, mps);
        dropParts(r.getPresentationName(), f.getParts(), gone);
        sim.println(TAG + ": report '" + r.getPresentationName() + "' A = D^2/2 = " + area + " m2, parts:"
          + names(f.getParts().getObjects()));
      } else if (r instanceof ScalarReport) {
        dropParts(r.getPresentationName(), ((ScalarReport) r).getParts(), gone);
      }
    }
    for (String n : FORCE_REPORTS) {
      Report r = report(n);
      if (!(r instanceof ForceCoefficientReport)
          || !new HashSet<Object>(((ForceCoefficientReport) r).getParts().getObjects()).equals(new HashSet<Object>(cubeNew))) {
        throw new RuntimeException(TAG + ": report '" + n + "' is not a force coefficient on " + cubeKept);
      }
    }

    region.getPartGroup().setQuery(null);
    region.getPartGroup().setObjects(fluid);
    for (Boundary b : new ArrayList<Boundary>(bm.getObjects())) {
      boolean empty = b.getPartSurfaceGroup().getObjects().isEmpty();
      if (gone.contains(b)) {
        if (!empty) {
          throw new RuntimeException(TAG + ": vanishing boundary '" + b.getPresentationName() + "' holds "
            + names(b.getPartSurfaceGroup().getObjects()));
        }
        bm.remove(b);
        sim.println(TAG + ": boundary '" + b.getPresentationName() + "' removed (cube face outside the half)");
      } else if (empty) {
        throw new RuntimeException(TAG + ": boundary '" + b.getPresentationName() + "' is empty after the swap");
      }
    }
    sim.println(TAG + ": region '" + REGION + "' holds " + FLUID_PART + ", boundaries:" + names(bm.getObjects()));
  }

  private void dropParts(String report, PartGroup group, List<Boundary> gone) {
    List<NamedObject> keep = new ArrayList<NamedObject>();
    boolean changed = false;
    for (Object o : group.getObjects()) {
      if (gone.contains(o)) {
        changed = true;
      } else {
        keep.add((NamedObject) o);
      }
    }
    if (changed) {
      group.setQuery(null);
      group.setObjects(keep.toArray(new NamedObject[0]));
      sim.println(TAG + ": report '" + report + "' parts ->" + names(keep));
    }
  }

  // What every custom control of the mesh operation holds, read before anything moves.
  private Map<String, List<String>> readControls() {
    Map<String, List<String>> held = new LinkedHashMap<String, List<String>>();
    for (Object o : meshOp().getCustomMeshControls().getObjects()) {
      CustomMeshControl ctrl = (CustomMeshControl) o;
      List<String> l = new ArrayList<String>();
      for (Object g : ctrl.getGeometryObjects().getObjects()) {
        l.add(((NamedObject) g).getPresentationName());
      }
      held.put(ctrl.getPresentationName(), l);
      sim.println(TAG + ": " + MESH_OP + " control '" + ctrl.getPresentationName() + "' ("
        + o.getClass().getSimpleName() + ") holds " + l);
    }
    return held;
  }

  private AutoMeshOperation meshOp() {
    MeshOperationManager ops = sim.get(MeshOperationManager.class);
    if (ops.hasObject(MESH_OP) == null) {
      throw new RuntimeException(TAG + ": no mesh operation '" + MESH_OP + "'; operations:" + names(ops.getObjects()));
    }
    return (AutoMeshOperation) ops.getObject(MESH_OP);
  }

  // Surface controls: each old surface swapped for the half surfaces of its boundary (the z = 0 plane joins
  // the control of the lateral faces, so they keep its prism and size settings); a vanishing
  // cube face maps to nothing. Volume controls hold parts, not surfaces, and are left as they are.
  private AutoMeshOperation repointControls(Map<String, List<String>> held, Map<String, String> oldToNew,
                                            Map<String, List<PartSurface>> target) {
    AutoMeshOperation mesh = meshOp();
    for (Object o : mesh.getCustomMeshControls().getObjects()) {
      if (!(o instanceof SurfaceCustomMeshControl)) {
        sim.println(TAG + ": control '" + ((NamedObject) o).getPresentationName() + "' ("
          + o.getClass().getSimpleName() + ") left as it is");
        continue;
      }
      SurfaceCustomMeshControl ctrl = (SurfaceCustomMeshControl) o;
      Set<PartSurface> mapped = new LinkedHashSet<PartSurface>();
      for (String oldName : held.get(ctrl.getPresentationName())) {
        String l = leaf(oldName);
        if (oldToNew.containsKey(l)) {
          mapped.addAll(target.get(oldToNew.get(l)));
        } else if (!Arrays.asList(CUBE_FACES).contains(l)) {
          throw new RuntimeException(TAG + ": control '" + ctrl.getPresentationName() + "' holds '" + oldName
            + "', not a face of the case");
        }
      }
      if (mapped.isEmpty()) {
        throw new RuntimeException(TAG + ": control '" + ctrl.getPresentationName() + "' maps to no surface");
      }
      ctrl.getGeometryObjects().setQuery(null);
      ctrl.getGeometryObjects().setObjects(mapped.toArray(new PartSurface[0]));
      sim.println(TAG + ": control '" + ctrl.getPresentationName() + "' -> " + names(mapped));
    }
    return mesh;
  }

  // The Subtract is created after the mesh operation; put back in front of it.
  private void moveSubtractBefore(MeshOperation subtract, MeshOperation mesh) {
    MeshOperationManager ops = sim.get(MeshOperationManager.class);
    List<MeshOperation> current = ops.getOrderedOperations();
    if (current.indexOf(subtract) < current.indexOf(mesh)) {
      return;
    }
    List<MeshOperation> order = new ArrayList<MeshOperation>();
    for (MeshOperation op : current) {
      if (op == subtract) {
        continue;
      }
      if (op == mesh) {
        order.add(subtract);
      }
      order.add(op);
    }
    ops.reorderMeshOperations(order);
    List<MeshOperation> after = ops.getOrderedOperations();
    if (after.indexOf(subtract) > after.indexOf(mesh)) {
      throw new RuntimeException(TAG + ": " + SUBTRACT_OP + " still after " + MESH_OP + ":" + names(after));
    }
    sim.println(TAG + ": operation order " + names(after));
  }

  // Set after the reorder and read back: a selection made before it does not survive.
  private void setMeshInput(AutoMeshOperation mesh) {
    mesh.getInputGeometryObjects().setQuery(null);
    mesh.getInputGeometryObjects().setObjects(part(FLUID_PART));
    List<String> got = new ArrayList<String>();
    for (Object o : mesh.getInputGeometryObjects().getObjects()) {
      got.add(((NamedObject) o).getPresentationName());
    }
    if (got.size() != 1 || !got.get(0).equals(FLUID_PART)) {
      throw new RuntimeException(TAG + ": " + MESH_OP + " input reads back " + got + ", not [" + FLUID_PART + "]");
    }
  }

  // ---- run mode ---------------------------------------------------------------------------------------

  private void doRun() {
    checkHalf();
    logCriterion();
    SimulationIterator it = sim.getSimulationIterator();
    int start = it.getCurrentIteration();
    int before = cdHistory().length;
    String verdict = null;
    int done = 0;
    while (done < MAX_ITER) {
      it.step(CHUNK, true);
      done += CHUNK;
      if (done == CHUNK && cdHistory().length - before != CHUNK) {
        throw new RuntimeException(TAG + ": " + CD_MONITOR + " gained " + (cdHistory().length - before)
          + " samples over " + CHUNK + " iterations; it must sample every iteration");
      }
      if (done >= WINDOW) {
        verdict = windowVerdict();
        // Every check logged with cy, so an oscillating or drifting run shows in the log (reported only; no SFD).
        sim.println("CUBE check it=" + done + " cy=" + report("cy").monitoredValue() + " " + verdict);
        if (verdict.startsWith("CONVERGED")) {
          break;
        }
      }
    }
    sim.println("CUBE " + verdict + " iterations=" + done + " from=" + start);
    sim.saveState(new File(OUT_DIR, sim.getPresentationName() + ".sim").getAbsolutePath());
    if (verdict == null || !verdict.startsWith("CONVERGED")) {
      throw new RuntimeException(TAG + ": not converged after " + done + " iterations: " + verdict);
    }
  }

  // "CONVERGED ..." when the cd range over the last WINDOW samples is under TOL_CD and every residual has
  // stalled; else "NOT_CONVERGED ..." with the figures.
  private String windowVerdict() {
    double[] cd = cdHistory();
    if (cd.length < WINDOW) {
      return "NOT_CONVERGED cd samples " + cd.length + " < " + WINDOW;
    }
    double mx = -Double.MAX_VALUE, mn = Double.MAX_VALUE;
    for (int i = cd.length - WINDOW; i < cd.length; i++) {
      mx = Math.max(mx, cd[i]);
      mn = Math.min(mn, cd[i]);
    }
    boolean ok = (mx - mn) < TOL_CD;
    StringBuilder sb = new StringBuilder(" cd=" + cd[cd.length - 1] + " range500=" + (mx - mn));
    for (String name : RESIDUALS) {
      Object o = sim.getMonitorManager().hasObject(name);
      if (!(o instanceof ResidualMonitor)) {
        throw new RuntimeException(TAG + ": no residual monitor '" + name + "'");
      }
      double[] y = ((ResidualMonitor) o).getAllYValues();
      if (y.length < WINDOW) {
        return "NOT_CONVERGED " + name + " samples " + y.length + " < " + WINDOW;
      }
      double first = mean(y, y.length - WINDOW, STALL_BLOCK), last = mean(y, y.length - STALL_BLOCK, STALL_BLOCK);
      if (first <= 0.0 || last <= 0.0) {
        throw new RuntimeException(TAG + ": residual '" + name + "' is not positive");
      }
      double decades = Math.log10(first / last);
      ok &= Math.abs(decades) < STALL_DECADES;
      sb.append(' ').append(name).append("_decades500=").append(decades);
    }
    return (ok ? "CONVERGED" : "NOT_CONVERGED") + sb;
  }

  private void logCriterion() {
    sim.println("CUBE criterion: cd range over " + WINDOW + " it < " + TOL_CD + ", residuals stalled when |log10("
      + "mean first " + STALL_BLOCK + " / mean last " + STALL_BLOCK + ")| < " + STALL_DECADES
      + " decades (CUBE_STALL_DECADES)");
  }

  private static double mean(double[] y, int from, int n) {
    double s = 0.0;
    for (int i = from; i < from + n; i++) {
      s += y[i];
    }
    return s / n;
  }

  private double[] cdHistory() {
    Object o = sim.getMonitorManager().hasObject(CD_MONITOR);
    if (!(o instanceof PlotableMonitor)) {
      throw new RuntimeException(TAG + ": no plotable monitor '" + CD_MONITOR + "'");
    }
    return ((PlotableMonitor) o).getAllYValues();
  }

  // The .sim must be a mesh-mode output of this macro: symmetry_z0 and lateral_yminus in the region (a quarter case has
  // no lateral_yminus), every force report on A = D^2/2 and along its axis (cy along y, cl along z).
  private void checkHalf() {
    BoundaryManager bm = sim.getRegionManager().getRegion(REGION).getBoundaryManager();
    if (bm.hasObject(SYM_Z0) == null || bm.hasObject("lateral_yminus") == null) {
      throw new RuntimeException(TAG + ": region '" + REGION + "' has no " + SYM_Z0 + " or lateral_yminus"
        + "; run mesh mode first");
    }
    for (int i = 0; i < FORCE_REPORTS.length; i++) {
      String n = FORCE_REPORTS[i];
      Report r = report(n);
      double a = ((ForceCoefficientReport) r).getReferenceArea().getSIValue();
      if (Math.abs(a - 0.5 * dRef * dRef) > 1e-9 * dRef * dRef) {
        throw new RuntimeException(TAG + ": report '" + n + "' has A = " + a + " m2, not D^2/2");
      }
      checkDirection(n, (ForceCoefficientReport) r, FORCE_AXES[i]);
    }
  }

  // cy must be along y (in the plane z = 0) and cl along z.
  private void checkDirection(String n, ForceCoefficientReport r, int ax) {
    DoubleVector dir = r.getDirection().getInternalVector();
    if (Math.abs(dir.get(ax)) <= Math.abs(dir.get((ax + 1) % 3))
        || Math.abs(dir.get(ax)) <= Math.abs(dir.get((ax + 2) % 3))) {
      throw new RuntimeException(TAG + ": report '" + n + "' direction [" + dir.get(0) + ", " + dir.get(1) + ", "
        + dir.get(2) + "] is not along " + "xyz".charAt(ax));
    }
  }

  // Full-domain case (CUBE_FULL=1): every force report on A = D^2.
  private void checkFullDomain() {
    for (String n : FORCE_REPORTS) {
      double a = ((ForceCoefficientReport) report(n)).getReferenceArea().getSIValue();
      if (Math.abs(a - dRef * dRef) > 1e-9 * dRef * dRef) {
        throw new RuntimeException(TAG + ": report '" + n + "' has A = " + a + " m2, not D^2 (CUBE_FULL=1)");
      }
    }
  }

  // ---- extract mode -----------------------------------------------------------------------------------

  private void doExtract() {
    if (FULL) {
      checkFullDomain();
    } else {
      checkHalf();
    }
    logCriterion();
    String verdict = windowVerdict();
    sim.println("CUBE " + verdict);
    boolean converged = verdict.startsWith("CONVERGED");
    if (!converged && !ACCEPT_NC) {
      throw new RuntimeException(TAG + ": the saved solution does not meet the stopping criterion: " + verdict);
    }
    String ncHead = "", ncRow = "";
    if (!converged) {
      double[] h = cdHistory();
      if (h.length < WINDOW) {
        throw new RuntimeException(TAG + ": cd samples " + h.length + " < " + WINDOW);
      }
      double mx = -Double.MAX_VALUE, mn = Double.MAX_VALUE, sm = 0.0;
      for (int i = h.length - WINDOW; i < h.length; i++) {
        mx = Math.max(mx, h[i]);
        mn = Math.min(mn, h[i]);
        sm += h[i];
      }
      ncHead = ",converged,cd_range500,cd_mean500";
      ncRow = String.format(Locale.ROOT, ",0,%.8e,%.8e", mx - mn, sm / WINDOW);
      sim.println("CUBE WARNING NOT CONVERGED, extracted as is (CUBE_ACCEPT_NOT_CONVERGED=1): cd_range500=" + (mx - mn)
        + " cd_mean500=" + (sm / WINDOW));
    }
    if (!DATA_DIR.isDirectory() && !DATA_DIR.mkdirs()) {
      throw new RuntimeException(TAG + ": cannot create " + DATA_DIR.getName());
    }
    double cd = report("cd").monitoredValue();
    double cl = report("cl").monitoredValue();
    double cy = report("cy").monitoredValue();
    double pRef = outletPressure();
    // The report averages Pressure/q; subtracting p_ref/q gives (p - p_ref)/q (a no-op while p_ref is 0 Pa).
    double cpBase = report(CP_BASE_REPORT).monitoredValue() - pRef / (0.5 * rhoRef * uRef * uRef);

    double[][] raw = centerline();
    int n = (int) Math.round((X1_D - X0_D) / DX_D);
    StringBuilder csv = new StringBuilder("x_D,Ux_U\n");
    for (int i = 0; i <= n; i++) {
      double x = X0_D + i * DX_D;
      csv.append(String.format(Locale.ROOT, "%.2f,%.8e%n", x, interp(raw, x)));
    }
    writeText("centerline_Ux.csv", csv.toString());

    double lr = reattachment(raw) - X0_D;
    writeText("coeffs.csv", "cd,cl,cy,Lr_D,cp_base,p_ref_Pa" + ncHead + "\n"
      + String.format(Locale.ROOT, "%.8e,%.8e,%.8e,%.6f,%.8e,%.6f", cd, cl, cy, lr, cpBase, pRef) + ncRow
      + String.format("%n"));
    sim.println("CUBE cd=" + cd + " cl=" + cl + " cy=" + cy + " Lr_D=" + lr + " cp_base=" + cpBase
      + " p_ref=" + pRef + " Pa (field Pressure) -> " + DATA_DIR.getName() + "/coeffs.csv, centerline_Ux.csv");
  }

  // p_ref = constant static pressure of the outlet, on the field Pressure; the cp
  // field function must be built on that field, not on AbsolutePressure.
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
    FieldFunction f = sim.getFieldFunctionManager().getFunction(CP_FUNCTION);
    if (!(f instanceof UserFieldFunction)) {
      throw new RuntimeException(TAG + ": no user field function '" + CP_FUNCTION + "'");
    }
    String def = ((UserFieldFunction) f).getDefinition();
    if (!def.contains("${StaticPressure}") || def.contains("AbsolutePressure")) {
      throw new RuntimeException(TAG + ": '" + CP_FUNCTION + "' is '" + def + "', not built on ${StaticPressure}");
    }
    sim.println(TAG + ": p_ref = outlet static pressure " + pRef + " Pa (gauge); " + CP_FUNCTION + " = " + def);
    return pRef;
  }

  // Raw Ux/U along y = 0, z = EDGE_OFFSET_D, x/D from X0_D to X1_D, sorted by x/D: [i][0] = x/D, [i][1] = Ux/U.
  // The exported table carries dimensional coordinates, so it is parsed and deleted.
  private double[][] centerline() {
    double e = EDGE_OFFSET_D * dRef;
    Region region = sim.getRegionManager().getRegion(REGION);
    LinePart line = sim.getPartManager().createLinePart(new NeoObjectVector(new Object[] {region}),
      new DoubleVector(new double[] {X0_D * dRef, 0.0, e}), new DoubleVector(new double[] {X1_D * dRef, 0.0, e}),
      LINE_RESOLUTION);
    line.setPresentationName("cube_centerline");
    XyzInternalTable t = (XyzInternalTable) sim.getTableManager().create("star.common.XyzInternalTable");
    t.setPresentationName("cube_centerline_tbl");
    FieldFunctionManager ffm = sim.getFieldFunctionManager();
    t.setFieldFunctions(new ArrayList<FieldFunction>(Arrays.asList(ffm.getFunction("x_D"),
      ffm.getFunction("u_over_U"))));
    t.getParts().setQuery(null);
    t.getParts().setObjects(line);
    t.setRepresentation(sim.getRepresentationManager().getDefaultFvRepresentation());
    t.extract();
    File tmp = new File(DATA_DIR, "centerline_raw.csv");
    t.export(tmp.getPath(), ",");

    List<double[]> rows = new ArrayList<double[]>();
    try {
      BufferedReader r = new BufferedReader(new FileReader(tmp));
      String[] head = r.readLine().split(",");
      int ix = -1, iu = -1;
      for (int i = 0; i < head.length; i++) {
        String h = head[i].replace("\"", "").trim();
        if (h.startsWith("x_D")) ix = i;
        if (h.startsWith("u_over_U")) iu = i;
      }
      if (ix < 0 || iu < 0) {
        r.close();
        throw new RuntimeException(TAG + ": table header has no x_D / u_over_U: " + Arrays.asList(head));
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
      throw new RuntimeException(TAG + ": centerline table has " + rows.size() + " rows for " + (LINE_RESOLUTION + 1)
        + " points");
    }
    Collections.sort(rows, new Comparator<double[]>() {
      public int compare(double[] a, double[] b) {
        return Double.compare(a[0], b[0]);
      }
    });
    // A point on the base face itself may be dropped; no-slip there gives Ux = 0 at x/D = X0_D.
    if (rows.get(0)[0] > X0_D) {
      rows.add(0, new double[] {X0_D, 0.0});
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

  // x/D of the first change of Ux/U from negative to non-negative downstream of the base.
  private double reattachment(double[][] r) {
    boolean reversed = false;
    for (int i = 1; i < r.length; i++) {
      if (r[i][1] < 0.0) {
        reversed = true;
      } else if (reversed && r[i - 1][1] < 0.0) {
        return r[i - 1][0] - r[i - 1][1] * (r[i][0] - r[i - 1][0]) / (r[i][1] - r[i - 1][1]);
      }
    }
    throw new RuntimeException(TAG + ": no reattachment on the centerline (reversed flow seen: " + reversed
      + "); centerline_Ux.csv is written");
  }

  // ---- helpers ----------------------------------------------------------------------------------------

  private Report report(String name) {
    Object o = sim.getReportManager().hasObject(name);
    if (!(o instanceof Report)) {
      throw new RuntimeException(TAG + ": no report '" + name + "'");
    }
    return (Report) o;
  }

  private GeometryPart part(String name) {
    SimulationPartManager parts = sim.get(SimulationPartManager.class);
    if (parts.hasObject(name) == null) {
      throw new RuntimeException(TAG + ": no geometry part '" + name + "'; parts:" + names(parts.getObjects()));
    }
    return parts.getPart(name);
  }

  private static String leaf(String name) {
    return name.substring(name.lastIndexOf('.') + 1);
  }

  private String surfaceDump(GeometryPart... ps) {
    StringBuilder sb = new StringBuilder();
    for (GeometryPart p : ps) {
      sb.append("\n  ").append(p.getPresentationName()).append(":").append(names(p.getPartSurfaces()));
    }
    return sb.toString();
  }

  private void partExtents(MeshPart p, double[] lo, double[] hi) {
    List<PartSurface> all = new ArrayList<PartSurface>(p.getPartSurfaces());
    double[][] l = new double[all.size()][3], h = new double[all.size()][3];
    faceExtents(p, all, l, h);
    for (int a = 0; a < 3; a++) {
      lo[a] = Double.MAX_VALUE;
      hi[a] = -Double.MAX_VALUE;
      for (int i = 0; i < all.size(); i++) {
        lo[a] = Math.min(lo[a], l[i][a]);
        hi[a] = Math.max(hi[a], h[i][a]);
      }
    }
  }

  // Min and max of Position components per face on the "Geometry" representation.
  private void faceExtents(GeometryPart p, List<PartSurface> surfaces, double[][] lo, double[][] hi) {
    PrimitiveFieldFunction position = (PrimitiveFieldFunction) sim.getFieldFunctionManager().getFunction("Position");
    ReportManager rm = sim.getReportManager();
    PartRepresentation geometry = (PartRepresentation) sim.getRepresentationManager().getObject("Geometry");
    List<ScalarReport> created = new ArrayList<ScalarReport>();
    try {
      for (int a = 0; a < 3; a++) {
        VectorComponentFieldFunction component = (VectorComponentFieldFunction) position.getComponentFunction(a);
        for (int i = 0; i < surfaces.size(); i++) {
          PartSurface face = surfaces.get(i);
          ScalarReport minR = rm.create("star.base.report.MinReport");
          minR.setPresentationName(TAG + "_tmp_min_" + p.getPresentationName() + "_" + a + "_" + i);
          minR.setFieldFunction(component);
          minR.getParts().setQuery(null);
          minR.getParts().setObjects(face);
          minR.setRepresentation(geometry);
          created.add(minR);
          ScalarReport maxR = rm.create("star.base.report.MaxReport");
          maxR.setPresentationName(TAG + "_tmp_max_" + p.getPresentationName() + "_" + a + "_" + i);
          maxR.setFieldFunction(component);
          maxR.getParts().setQuery(null);
          maxR.getParts().setObjects(face);
          maxR.setRepresentation(geometry);
          created.add(maxR);
          lo[i][a] = minR.getValue(face);
          hi[i][a] = maxR.getValue(face);
        }
      }
    } finally {
      for (ScalarReport r : created) {
        rm.remove(r);
      }
    }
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

  private String names(Collection<?> objects) {
    StringBuilder sb = new StringBuilder();
    for (Object o : objects) {
      sb.append(" '").append(((NamedObject) o).getPresentationName()).append("'");
    }
    return sb.toString();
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
