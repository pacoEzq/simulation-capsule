// cube_re100_inlet15.java -- longer inlet for the cube at Re 100: the domain upstream face goes to x/D = CUBE_XIN_D.
// Works on the active simulation (the capsule case cube_re0100). Three modes, chosen with CUBE_MODE:
//   mesh     domain_box is left as it is; a new block cube_re100_inlet15_block spans x from CUBE_XIN_D * D (default -15)
//            to the x max of domain_box, with its y and z; cube_re100_inlet15_subtract (block minus cube_solid) gives
//            fluid_e15, which replaces the fluid part in the region and is remeshed with the case's mesh_cube
//            (input, surface controls and operation order re-pointed as cube_re300_quarter.java). All ten boundaries keep
//            name, type and conditions and are re-pointed at the faces of the same name; nothing is renamed
//            or removed and the force reports keep A = D^2. Stops if cube_re100_inlet15_block, cube_re100_inlet15_subtract or
//            fluid_e15 already exist. Checks the flat coordinate of each domain boundary (inlet at the new x,
//            outlet and laterals on the planes of domain_box), that no boundary is empty, that the min cell
//            centroid x of the region lies in [xin, xin + base size] and that the cell count is above 501860.
//            Prints "E15 cells=<n> xin_D=<v>". Saves CUBE_OUT (default cube_re0100_e15.sim) in user.dir;
//            never saves over the open .sim.
//   run      steady laminar iterations in chunks until the residuals stall and |max - min| of cd over the last
//            500 iterations is under 1e-5, at most 15000 iterations counted from the start of this mode; needs
//            Re = CUBE_RE (default 100). Saves the .sim under its own name in user.dir; not converged: saved,
//            then the macro exits with status 1.
//   extract  re-checks that criterion and writes in user.dir/cube_re100_inlet15_out: coeffs.csv (cd, cl, cy, cells,
//            iterations, xin_D, converged) and axial_u.csv (x_D, u_over_U on y = z = 0, x/D = -5..-0.5, raw
//            line rows sorted by x, not resampled). Reads xin_D from the inlet, so the unmodified 5D case is
//            measured with the same instrument. Does not save the .sim.
// run and extract do not depend on the fluid part's name (fluid on the 5D case, fluid_e15 on the 15D one).
// Launch: CUBE_MODE=mesh starccm+ -batch cube_re100_inlet15.java <copy of the case>.sim
// Any exception is printed as "E15 ERROR <class>: <message>" and the macro leaves with status 1.
package macro;

import java.io.*;
import java.util.*;
import star.base.neo.*;
import star.base.report.*;
import star.common.*;
import star.flow.*;
import star.meshing.*;
import star.vis.*;

public class cube_re100_inlet15 extends StarMacro {

  private static final String TAG = "cube_re100_inlet15";
  private static final String MODE = envString("CUBE_MODE", "");
  private static final File OUT_DIR = new File(System.getProperty("user.dir"));
  private static final String OUT_SIM = envString("CUBE_OUT", "cube_re0100_e15.sim");
  private static final File DATA_DIR = new File(OUT_DIR, "cube_re100_inlet15_out");
  private static final double XIN_D = envDouble("CUBE_XIN_D", -15.0);
  private static final double RE = envDouble("CUBE_RE", 100.0);

  private static final String CUBE_PART = envString("CUBE_CUBE_PART", "cube_solid");
  private static final String DOMAIN_PART = envString("CUBE_DOMAIN_PART", "domain_box");
  private static final String FLUID_PART = envString("CUBE_FLUID_PART", "fluid");
  private static final String REGION = envString("CUBE_REGION", "fluid");
  private static final String MESH_OP = envString("CUBE_MESHOP", "mesh_cube");

  private static final String BLOCK_PART = "cube_re100_inlet15_block";
  private static final String SUBTRACT_OP = "cube_re100_inlet15_subtract";
  private static final String NEW_FLUID_PART = "fluid_e15";

  private static final String INLET = "inlet";
  // Domain boundaries by side ("x-" = x min), kept with their names, types and conditions; inlet and outlet
  // first (the E15 line reads the inlet as row 0).
  private static final String[][] DOMAIN_FACES = {
    {"x-", INLET}, {"x+", "outlet"}, {"y-", "lateral_yminus"}, {"y+", "lateral_yplus"},
    {"z-", "lateral_zminus"}, {"z+", "lateral_zplus"}};
  private static final String[] CUBE_FACES =
    {"cube_back", "cube_bottom", "cube_front", "cube_left", "cube_right", "cube_top"};

  private static final String[] FORCE_REPORTS = {"cd", "cl", "cy"};
  private static final String CD_MONITOR = "cd_monitor";
  private static final String[] RESIDUALS = {"Continuity", "X-momentum", "Y-momentum", "Z-momentum"};

  private static final double RE_TOL = 1e-6;
  private static final int CHUNK = 100;
  private static final int WINDOW = 500;       // iterations, cd monitor sampled every iteration
  private static final int MAX_ITER = 15000;   // counted from the start of run mode
  private static final double TOL_CD = 1e-5;   // |max - min| of cd over WINDOW
  // Residual stall as cube_re300_quarter.java: |log10(mean of first STALL_BLOCK / mean of last STALL_BLOCK)| over the window.
  private static final int STALL_BLOCK = 100;
  private static final double STALL_DECADES = envDouble("CUBE_STALL_DECADES", 0.1);

  private static final double AX0_D = -5.0, AX1_D = -0.5;
  private static final int LINE_RESOLUTION = 181;

  private static final double FACE_FLAT_TOLERANCE = 1e-6;
  private static final double FACE_SPLIT_ANGLE = 89.0; // as cube_re300_quarter.java
  private static final long M_CELLS = 501860L;

  private Simulation sim;
  private double dRef, uRef, rhoRef;

  @Override
  public void execute() {
    try {
      e15();
    } catch (Throwable t) {
      String msg = "E15 ERROR " + t.getClass().getName() + ": " + t.getMessage();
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

  private void e15() {
    if (!MODE.equals("mesh") && !MODE.equals("run") && !MODE.equals("extract")) {
      throw new RuntimeException(TAG + ": set CUBE_MODE to mesh | run | extract (got '" + MODE + "')");
    }
    sim = getActiveSimulation();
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

  // D, U, rho from the global parameters; U deduced from Re, U = Re mu / (rho D), must equal the parameter U.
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
      models.add(m.getClass().getSimpleName());
    }
    if (!models.contains("SteadyModel") || !models.contains("LaminarModel")) {
      throw new RuntimeException(TAG + ": '" + physics.getPresentationName() + "' is not steady laminar; models "
        + models);
    }
  }

  // ---- mesh mode --------------------------------------------------------------------------------------

  private void doMesh() {
    if ((sim.getPresentationName() + ".sim").equals(OUT_SIM)) {
      throw new RuntimeException(TAG + ": CUBE_OUT equals the open .sim name; the open .sim is never saved over");
    }
    sim.clearSolution();
    checkFreeNames();
    Region region = sim.getRegionManager().getRegion(REGION);
    BoundaryManager bm = region.getBoundaryManager();
    for (String b : allBoundaries()) {
      if (bm.hasObject(b) == null) {
        throw new RuntimeException(TAG + ": region '" + REGION + "' has no boundary '" + b + "'; boundaries:"
          + names(bm.getObjects()));
      }
    }
    MeshPart cube = (MeshPart) part(CUBE_PART);
    MeshPart domain = (MeshPart) part(DOMAIN_PART);
    GeometryPart oldFluid = part(FLUID_PART);
    Map<String, List<String>> controlSurfaces = readControls();

    double[] clo = new double[3], chi = new double[3], dlo = new double[3], dhi = new double[3];
    partExtents(cube, clo, chi);
    partExtents(domain, dlo, dhi);
    double xin = XIN_D * dRef;
    double size = Math.max(dhi[0] - Math.min(dlo[0], xin), Math.max(dhi[1] - dlo[1], dhi[2] - dlo[2]));
    double tol = FACE_FLAT_TOLERANCE * size;
    if (xin >= clo[0] - tol) {
      throw new RuntimeException(TAG + ": CUBE_XIN_D " + XIN_D + " puts the inlet at x " + xin
        + " m, not upstream of the cube (x min " + clo[0] + " m)");
    }
    sim.println(TAG + ": " + DOMAIN_PART + " x [" + dlo[0] + ", " + dhi[0] + "] y [" + dlo[1] + ", " + dhi[1]
      + "] z [" + dlo[2] + ", " + dhi[2] + "] m; inlet x/D " + (dlo[0] / dRef) + " -> " + XIN_D);

    nameCubeFaces(cube, oldFluid, region, clo, chi, tol);
    Map<String, String> cubeSide = sides(cube, new ArrayList<PartSurface>(cube.getPartSurfaces()), clo, chi, tol);
    if (!cubeSide.keySet().equals(new TreeSet<String>(Arrays.asList(CUBE_FACES)))) {
      throw new RuntimeException(TAG + ": surfaces of '" + CUBE_PART + "' " + cubeSide.keySet()
        + " are not the case's cube faces " + Arrays.asList(CUBE_FACES));
    }

    double[] blo = {xin, dlo[1], dlo[2]};
    MeshPart block = longBlock(blo, dhi, tol);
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
    fluid.setPresentationName(NEW_FLUID_PART);

    // New surfaces by boundary name (leaf name: the Subtract may prefix the input part name).
    Map<String, List<PartSurface>> target = new LinkedHashMap<String, List<PartSurface>>();
    for (String b : allBoundaries()) {
      target.put(b, new ArrayList<PartSurface>());
    }
    for (PartSurface ps : fluid.getPartSurfaces()) {
      List<PartSurface> l = target.get(leaf(ps.getPresentationName()));
      if (l == null) {
        throw new RuntimeException(TAG + ": surface '" + ps.getPresentationName() + "' of " + NEW_FLUID_PART
          + " is none of " + target.keySet() + surfaceDump(block, cube, fluid));
      }
      l.add(ps);
    }
    for (Map.Entry<String, List<PartSurface>> e : target.entrySet()) {
      if (e.getValue().isEmpty()) {
        throw new RuntimeException(TAG + ": no surface of " + NEW_FLUID_PART + " for '" + e.getKey() + "'"
          + surfaceDump(block, cube, fluid));
      }
    }
    sim.println(TAG + ": surfaces after " + SUBTRACT_OP + surfaceDump(block, cube, fluid));

    assignRegion(region, oldFluid, fluid, target);
    AutoMeshOperation mesh = repointControls(controlSurfaces, target);
    moveSubtractBefore(subtract, mesh);
    setMeshInput(mesh);

    mesh.execute();
    for (String b : allBoundaries()) {
      if (bm.getBoundary(b).getPartSurfaceGroup().getObjects().isEmpty()) {
        throw new RuntimeException(TAG + ": boundary '" + b + "' has no faces after " + MESH_OP);
      }
    }
    double[][] after = boundaryExtents(bm);
    checkFlat(after, xin, dlo, dhi, tol);

    long cells = cellCount();
    double cellXmin = cellMinX(region);
    double base = mesh.getDefaultValues().get(BaseSize.class).getSIValue();
    sim.println("E15 cells=" + cells + " xin_D=" + (after[0][0] / dRef));
    sim.println(TAG + ": min cell centroid x " + cellXmin + " m, expected in [" + xin + ", " + (xin + base)
      + "] (base size " + base + " m)");
    if (cellXmin < xin - tol || cellXmin > xin + base) {
      throw new RuntimeException(TAG + ": min cell centroid x " + cellXmin + " m not in [" + xin + ", "
        + (xin + base) + "]");
    }
    if (cells <= M_CELLS) {
      throw new RuntimeException(TAG + ": " + cells + " cells, not more than M's " + M_CELLS);
    }
    File out = new File(OUT_DIR, OUT_SIM);
    sim.saveState(out.getAbsolutePath());
    sim.println(TAG + ": saved " + out.getName());
  }

  private List<String> allBoundaries() {
    List<String> all = new ArrayList<String>(domainBoundaries());
    all.addAll(Arrays.asList(CUBE_FACES));
    return all;
  }

  private List<String> domainBoundaries() {
    List<String> all = new ArrayList<String>();
    for (String[] f : DOMAIN_FACES) {
      all.add(f[1]);
    }
    return all;
  }

  private void checkFreeNames() {
    SimulationPartManager parts = sim.get(SimulationPartManager.class);
    for (String n : new String[] {BLOCK_PART, SUBTRACT_OP, NEW_FLUID_PART}) {
      if (parts.hasObject(n) != null) {
        throw new RuntimeException(TAG + ": part '" + n + "' already exists; run mesh mode on the 5D case");
      }
    }
    if (sim.get(MeshOperationManager.class).hasObject(SUBTRACT_OP) != null) {
      throw new RuntimeException(TAG + ": operation '" + SUBTRACT_OP + "' already exists; run mesh mode on the 5D case");
    }
  }

  // Block [xin, domain x max] x [domain y] x [domain z], its six faces split and named after the boundary on
  // the same side (cube_re300_quarter.java quarterBlock).
  private MeshPart longBlock(double[] lo, double[] hi, double tol) {
    SimpleBlockPart block = sim.get(MeshPartFactory.class).createNewBlockPart(sim.getGeometryPartManager());
    block.setCorners(new DoubleVector(new double[] {lo[0], lo[1], lo[2]}),
      new DoubleVector(new double[] {hi[0], hi[1], hi[2]}));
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
      mgr.splitPartSurfacesByAngle(faces, FACE_SPLIT_ANGLE);
      faces = new ArrayList<PartSurface>(mgr.getPartSurfaces());
    }
    if (faces.size() != 6) {
      throw new RuntimeException(TAG + ": '" + BLOCK_PART + "' has " + faces.size() + " surfaces, expected 6:"
        + names(faces));
    }
    Map<String, String> side = sides(block, faces, lo, hi, tol);
    Map<String, String> bySide = new HashMap<String, String>();
    for (String[] f : DOMAIN_FACES) {
      bySide.put(f[0], f[1]);
    }
    Map<String, PartSurface> byName = new HashMap<String, PartSurface>();
    for (PartSurface ps : faces) {
      byName.put(ps.getPresentationName(), ps);
    }
    for (Map.Entry<String, String> e : side.entrySet()) {
      byName.get(e.getKey()).setPresentationName(bySide.get(e.getValue()));
    }
    sim.println(TAG + ": " + BLOCK_PART + " x [" + lo[0] + ", " + hi[0] + "] y [" + lo[1] + ", " + hi[1] + "] z ["
      + lo[2] + ", " + hi[2] + "] m, faces:" + names(mgr.getPartSurfaces()));
    return block;
  }

  // As cube_re300_quarter.java: a cube kept as one surface is split by FACE_SPLIT_ANGLE and each face named after the
  // case boundary cube_* on the same side, read from that boundary's surface in the old fluid part.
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
          + FLUID_PART + "', expected 1:" + names(on));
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

  // Side ("x-", "y+", ...) of every face of a box-like part whose extents are lo..hi (cube_re300_quarter.java).
  private Map<String, String> sides(GeometryPart p, List<PartSurface> faces, double[] lo, double[] hi, double tol) {
    double[][] fl = new double[faces.size()][3], fh = new double[faces.size()][3];
    faceExtents(p.getPresentationName(), faces, fl, fh);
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

  // Region swap as cube_re300_quarter.java with the whole domain: every boundary keeps name, type and conditions and is
  // re-pointed at the surface of the same name on the new part; nothing renamed or removed, A stays D^2.
  private void assignRegion(Region region, GeometryPart oldFluid, GeometryPart fluid,
                            Map<String, List<PartSurface>> target) {
    Collection<?> inRegion = region.getPartGroup().getObjects();
    if (inRegion.size() != 1 || !inRegion.contains(oldFluid)) {
      throw new RuntimeException(TAG + ": region '" + REGION + "' should hold only part '" + FLUID_PART
        + "'; holds:" + names(inRegion));
    }
    region.getPartGroup().setQuery(null);
    region.getPartGroup().setObjects(oldFluid, fluid);
    BoundaryManager bm = region.getBoundaryManager();
    for (Map.Entry<String, List<PartSurface>> e : target.entrySet()) {
      Boundary b = bm.getBoundary(e.getKey());
      b.getPartSurfaceGroup().setQuery(null);
      b.getPartSurfaceGroup().setObjects(e.getValue().toArray(new PartSurface[0]));
      sim.println(TAG + ": boundary '" + e.getKey() + "' (" + b.getBoundaryType().getClass().getSimpleName()
        + ") on " + names(e.getValue()));
    }
    region.getPartGroup().setQuery(null);
    region.getPartGroup().setObjects(fluid);
    for (Boundary b : new ArrayList<Boundary>(bm.getObjects())) {
      if (b.getPartSurfaceGroup().getObjects().isEmpty()) {
        throw new RuntimeException(TAG + ": boundary '" + b.getPresentationName() + "' is empty after the swap");
      }
    }

    List<Boundary> cubeB = new ArrayList<Boundary>();
    for (String c : CUBE_FACES) {
      cubeB.add(bm.getBoundary(c));
    }
    for (String n : FORCE_REPORTS) {
      Report r = report(n);
      if (!(r instanceof ForceCoefficientReport)
          || !new HashSet<Object>(((ForceCoefficientReport) r).getParts().getObjects()).equals(new HashSet<Object>(cubeB))) {
        throw new RuntimeException(TAG + ": report '" + n + "' is not a force coefficient on " + Arrays.asList(CUBE_FACES));
      }
      double a = ((ForceCoefficientReport) r).getReferenceArea().getSIValue();
      if (Math.abs(a - dRef * dRef) > 1e-9 * dRef * dRef) {
        throw new RuntimeException(TAG + ": report '" + n + "' has A = " + a + " m2, not D^2");
      }
    }
    // Every report on boundaries must still point at boundaries of the region.
    Set<Object> valid = new HashSet<Object>(bm.getObjects());
    for (Report r : sim.getReportManager().getObjects()) {
      PartGroup g = r instanceof ForceCoefficientReport ? ((ForceCoefficientReport) r).getParts()
        : r instanceof ScalarReport ? ((ScalarReport) r).getParts() : null;
      if (g == null) {
        continue;
      }
      for (Object o : g.getObjects()) {
        if (o instanceof Boundary && !valid.contains(o)) {
          throw new RuntimeException(TAG + ": report '" + r.getPresentationName() + "' points at boundary '"
            + ((Boundary) o).getPresentationName() + "', not in region '" + REGION + "'");
        }
      }
    }
    sim.println(TAG + ": region '" + REGION + "' holds " + NEW_FLUID_PART + ", boundaries:" + names(bm.getObjects()));
  }

  // What every custom control of the mesh operation holds, read before anything moves (cube_re300_quarter.java).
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

  // Surface controls: each old surface swapped for the new surfaces of the same name. Volume controls hold
  // parts, not surfaces, and are left as they are.
  private AutoMeshOperation repointControls(Map<String, List<String>> held, Map<String, List<PartSurface>> target) {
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
        List<PartSurface> t = target.get(leaf(oldName));
        if (t == null) {
          throw new RuntimeException(TAG + ": control '" + ctrl.getPresentationName() + "' holds '" + oldName
            + "', not a face of the case");
        }
        mapped.addAll(t);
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

  // The Subtract is created after the mesh operation; put back in front of it (cube_re300_quarter.java).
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

  // Set after the reorder and read back (cube_re300_quarter.java).
  private void setMeshInput(AutoMeshOperation mesh) {
    mesh.getInputGeometryObjects().setQuery(null);
    mesh.getInputGeometryObjects().setObjects(part(NEW_FLUID_PART));
    List<String> got = new ArrayList<String>();
    for (Object o : mesh.getInputGeometryObjects().getObjects()) {
      got.add(((NamedObject) o).getPresentationName());
    }
    if (got.size() != 1 || !got.get(0).equals(NEW_FLUID_PART)) {
      throw new RuntimeException(TAG + ": " + MESH_OP + " input reads back " + got + ", not [" + NEW_FLUID_PART + "]");
    }
  }

  // Extents of the domain boundaries, in DOMAIN_FACES order: row k = {xlo, ylo, zlo, xhi, yhi, zhi}.
  private double[][] boundaryExtents(BoundaryManager bm) {
    List<String> domainFaces = domainBoundaries();
    double[][] out = new double[domainFaces.size()][6];
    for (int k = 0; k < domainFaces.size(); k++) {
      List<PartSurface> s = new ArrayList<PartSurface>(bm.getBoundary(domainFaces.get(k)).getPartSurfaceGroup()
        .getObjects());
      if (s.isEmpty()) {
        throw new RuntimeException(TAG + ": boundary '" + domainFaces.get(k) + "' has no faces");
      }
      double[][] l = new double[s.size()][3], h = new double[s.size()][3];
      faceExtents(domainFaces.get(k), s, l, h);
      for (int a = 0; a < 3; a++) {
        out[k][a] = Double.MAX_VALUE;
        out[k][a + 3] = -Double.MAX_VALUE;
        for (int i = 0; i < s.size(); i++) {
          out[k][a] = Math.min(out[k][a], l[i][a]);
          out[k][a + 3] = Math.max(out[k][a + 3], h[i][a]);
        }
      }
    }
    return out;
  }

  // Face extents come from Min/Max reports on the Geometry representation, evaluated at tessellation
  // centroids: only the flat coordinate of a face is exact, so only that is checked. inlet at x = xin, outlet
  // at the x max of domain_box, each lateral at its y or z of domain_box. One short line per failing boundary.
  private void checkFlat(double[][] a, double xin, double[] dlo, double[] dhi, double tol) {
    StringBuilder bad = new StringBuilder();
    for (int k = 0; k < DOMAIN_FACES.length; k++) {
      String side = DOMAIN_FACES[k][0];
      int ax = side.charAt(0) - 'x';
      double want = side.equals("x-") ? xin : side.charAt(1) == '-' ? dlo[ax] : dhi[ax];
      if (Math.abs(a[k][ax] - want) > tol || Math.abs(a[k][ax + 3] - want) > tol) {
        bad.append("\n  " + DOMAIN_FACES[k][1] + " " + "xyz".charAt(ax) + " expected " + want + " measured ["
          + a[k][ax] + ", " + a[k][ax + 3] + "]");
      }
    }
    if (bad.length() > 0) {
      throw new RuntimeException(TAG + ": domain boundaries off their planes:" + bad);
    }
    sim.println(TAG + ": inlet at x " + xin + " m; outlet and laterals on their planes");
  }

  // Min of the x Position over the region's cells on the volume mesh (temporary report, removed afterwards).
  private double cellMinX(Region region) {
    PrimitiveFieldFunction position = (PrimitiveFieldFunction) sim.getFieldFunctionManager().getFunction("Position");
    ReportManager rm = sim.getReportManager();
    ScalarReport minR = rm.create("star.base.report.MinReport");
    try {
      minR.setPresentationName(TAG + "_tmp_cell_xmin");
      minR.setFieldFunction((VectorComponentFieldFunction) position.getComponentFunction(0));
      minR.getParts().setQuery(null);
      minR.getParts().setObjects(region);
      minR.setRepresentation(sim.getRepresentationManager().getDefaultFvRepresentation());
      return minR.getReportMonitorValue();
    } finally {
      rm.remove(minR);
    }
  }

  private long cellCount() {
    return ((FvRepresentation) sim.getRepresentationManager().getDefaultFvRepresentation()).getCellCount();
  }

  // ---- run mode ---------------------------------------------------------------------------------------

  private void doRun() {
    checkReports();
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
        if (verdict.startsWith("CONVERGED")) {
          break;
        }
      }
    }
    sim.println("E15 " + verdict + " iterations=" + done + " from=" + start);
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
    sim.println("E15 criterion: cd range over " + WINDOW + " it < " + TOL_CD + ", residuals stalled when |log10("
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

  private void checkReports() {
    for (String n : FORCE_REPORTS) {
      if (!(report(n) instanceof ForceCoefficientReport)) {
        throw new RuntimeException(TAG + ": report '" + n + "' is not a force coefficient");
      }
    }
  }

  // ---- extract mode -----------------------------------------------------------------------------------

  private void doExtract() {
    checkReports();
    logCriterion();
    String verdict = windowVerdict();
    sim.println("E15 " + verdict);
    boolean converged = verdict.startsWith("CONVERGED");
    if (!converged) {
      sim.println("E15 WARNING NOT CONVERGED, extracted with converged=0");
    }
    if (!DATA_DIR.isDirectory() && !DATA_DIR.mkdirs()) {
      throw new RuntimeException(TAG + ": cannot create " + DATA_DIR.getName());
    }
    BoundaryManager bm = sim.getRegionManager().getRegion(REGION).getBoundaryManager();
    if (bm.hasObject(INLET) == null) {
      throw new RuntimeException(TAG + ": region '" + REGION + "' has no boundary '" + INLET + "'");
    }
    List<PartSurface> in = new ArrayList<PartSurface>(bm.getBoundary(INLET).getPartSurfaceGroup().getObjects());
    if (in.isEmpty()) {
      throw new RuntimeException(TAG + ": boundary '" + INLET + "' has no faces");
    }
    double[][] l = new double[in.size()][3], h = new double[in.size()][3];
    faceExtents(INLET, in, l, h);
    double xinMin = Double.MAX_VALUE, xinMax = -Double.MAX_VALUE;
    for (int i = 0; i < in.size(); i++) {
      xinMin = Math.min(xinMin, l[i][0]);
      xinMax = Math.max(xinMax, h[i][0]);
    }
    if (xinMax - xinMin > FACE_FLAT_TOLERANCE * Math.max(dRef, Math.abs(xinMin))) {
      throw new RuntimeException(TAG + ": inlet is not flat in x: [" + xinMin + ", " + xinMax + "] m");
    }
    double xinD = xinMin / dRef; // flat coordinate only: exact on the tessellation, unlike the span
    if (xinD > AX0_D) {
      throw new RuntimeException(TAG + ": inlet at x/D " + xinD + " is inside the sampled line from " + AX0_D);
    }

    double cd = report("cd").monitoredValue();
    double cl = report("cl").monitoredValue();
    double cy = report("cy").monitoredValue();
    long cells = cellCount();
    int iterations = sim.getSimulationIterator().getCurrentIteration();

    double[][] raw = axialLine();
    StringBuilder csv = new StringBuilder("x_D,u_over_U\n");
    for (double[] r : raw) {
      csv.append(String.format(Locale.ROOT, "%.6f,%.8e%n", r[0], r[1]));
    }
    writeText("axial_u.csv", csv.toString());
    writeText("coeffs.csv", "cd,cl,cy,cells,iterations,xin_D,converged\n"
      + String.format(Locale.ROOT, "%.8e,%.8e,%.8e,%d,%d,%.6f,%d%n", cd, cl, cy, cells, iterations, xinD,
        converged ? 1 : 0));
    sim.println("E15 cd=" + cd + " cl=" + cl + " cy=" + cy + " cells=" + cells + " iterations=" + iterations
      + " xin_D=" + xinD + " converged=" + (converged ? 1 : 0) + " -> " + DATA_DIR.getName()
      + "/coeffs.csv, axial_u.csv (" + raw.length + " rows)");
  }

  // Raw u_over_U along y = z = 0, x/D from AX0_D to AX1_D, sorted by x/D: [i][0] = x/D, [i][1] = u_over_U.
  // The exported table is parsed and deleted; the line part and the table stay in the (unsaved) session.
  private double[][] axialLine() {
    Region region = sim.getRegionManager().getRegion(REGION);
    LinePart line = sim.getPartManager().createLinePart(new NeoObjectVector(new Object[] {region}),
      new DoubleVector(new double[] {AX0_D * dRef, 0.0, 0.0}), new DoubleVector(new double[] {AX1_D * dRef, 0.0, 0.0}),
      LINE_RESOLUTION);
    line.setPresentationName("cube_re100_inlet15_axis");
    XyzInternalTable t = (XyzInternalTable) sim.getTableManager().create("star.common.XyzInternalTable");
    t.setPresentationName("cube_re100_inlet15_axis_tbl");
    FieldFunctionManager ffm = sim.getFieldFunctionManager();
    t.setFieldFunctions(new ArrayList<FieldFunction>(Arrays.asList(ffm.getFunction("x_D"),
      ffm.getFunction("u_over_U"))));
    t.getParts().setQuery(null);
    t.getParts().setObjects(line);
    t.setRepresentation(sim.getRepresentationManager().getDefaultFvRepresentation());
    t.extract();
    File tmp = new File(DATA_DIR, "axial_raw.csv");
    t.export(tmp.getPath(), ",");

    List<double[]> rows = new ArrayList<double[]>();
    try {
      BufferedReader r = new BufferedReader(new FileReader(tmp));
      String[] head = r.readLine().split(",");
      int ix = -1, iu = -1;
      for (int i = 0; i < head.length; i++) {
        String hd = head[i].replace("\"", "").trim();
        if (hd.startsWith("x_D")) ix = i;
        if (hd.startsWith("u_over_U")) iu = i;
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
      throw new RuntimeException(TAG + ": axis table has " + rows.size() + " rows for " + (LINE_RESOLUTION + 1)
        + " points");
    }
    Collections.sort(rows, new Comparator<double[]>() {
      public int compare(double[] a, double[] b) {
        return Double.compare(a[0], b[0]);
      }
    });
    sim.println(TAG + ": axis " + rows.size() + " rows, x/D [" + rows.get(0)[0] + ", "
      + rows.get(rows.size() - 1)[0] + "]");
    return rows.toArray(new double[0][]);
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
    faceExtents(p.getPresentationName(), all, l, h);
    for (int a = 0; a < 3; a++) {
      lo[a] = Double.MAX_VALUE;
      hi[a] = -Double.MAX_VALUE;
      for (int i = 0; i < all.size(); i++) {
        lo[a] = Math.min(lo[a], l[i][a]);
        hi[a] = Math.max(hi[a], h[i][a]);
      }
    }
  }

  // Min and max of Position components per face on the "Geometry" representation (as cube_re300_quarter.java).
  private void faceExtents(String label, List<PartSurface> surfaces, double[][] lo, double[][] hi) {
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
          minR.setPresentationName(TAG + "_tmp_min_" + label + "_" + a + "_" + i);
          minR.setFieldFunction(component);
          minR.getParts().setQuery(null);
          minR.getParts().setObjects(face);
          minR.setRepresentation(geometry);
          created.add(minR);
          ScalarReport maxR = rm.create("star.base.report.MaxReport");
          maxR.setPresentationName(TAG + "_tmp_max_" + label + "_" + a + "_" + i);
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
