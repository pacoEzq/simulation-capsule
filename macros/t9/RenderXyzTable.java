// RenderXyzTable.java
// Draws any XYZ table: one PNG per (table, scalar column), mapped by position onto the region of a .sim.
// Part 9 chain, third step. Simcenter STAR-CCM+ 2606; run there on 24.11.2026 (14 PNG from the
// render tables of t9/tools/pod_modes.py).
// Drawn on the 2D region, smooth filled (a probe part draws one glyph per point);
// title lines share one height, fitted to the image width.
// Only the cells inside the X-Y box of the table are drawn; lightness-monotonic colormap
// (SPEC 3.3, default viridis, imported when the .sim lacks it) in 255 levels.
//
// Settings: read from t9_render.properties in the working directory (no environment variables).
// Keys: sim (required, .sim path), table (required, a CSV with X, Y, Z columns or a directory of
// such CSVs), column (optional, a single column; default every non-XYZ column), mask (optional boundary
// name masked in gray), region (default "fluid", or the only region of the .sim), title_k (glyph
// width over height, default 0.40), title_h (largest title height, default 0.035), colormap (default
// "viridis"), colormap_dir (where <colormap>.colormap is imported from when the .sim lacks the table;
// default the macro's directory),
// out (default working directory), px (default 2400),
// views (optional; when set, only the listed table/column pairs are drawn): entries separated by
// ";" (so no ";" inside a title), each "table:column=png|a|title line 1|title line 2..." where png is the file name without
// .png, a the fixed symmetric range -a..+a (empty = the column's own symmetric range) and each
// title line is burned in as its own annotation. Default title: "table, column".
// The .sim is never saved. Any exception is printed as "RENDER ERROR <class>: <message>" and
// rethrown.
package macro;

import java.awt.Color;
import java.io.*;
import java.util.*;

import star.common.*;
import star.base.neo.*;
import star.vis.*;

public class RenderXyzTable extends StarMacro {

  private static final String PROPERTIES_NAME = "t9_render.properties";
  private static final Properties PROPS = loadProps();

  private static final String SIM = setting("sim", "");
  private static final String TABLE = setting("table", "");
  private static final String COLUMN = setting("column", "");
  private static final String MASK = setting("mask", "");
  private static final String REGION = setting("region", "fluid");
  private static final String OUT = setting("out", System.getProperty("user.dir"));
  private static final int PX = Integer.parseInt(setting("px", "2400"));
  private static final double TITLE_K = Double.parseDouble(setting("title_k", "0.40"));
  private static final double TITLE_H = Double.parseDouble(setting("title_h", "0.035"));
  private static final double TITLE_X = 0.02;
  private static final String COLORMAP = setting("colormap", "viridis");
  private static final String COLORMAP_DIR = setting("colormap_dir", "");
  private static final int LEVELS = 255;
  private static final double TITLE_TOP = 0.96;

  private static final double MARGIN = 0.05;
  private static final double VIEW_ANGLE = 30.0;
  private static final String SCENE = "xyz_scene";

  private Simulation sim;
  private Map<String, String[]> views;
  private final List<SimpleAnnotation> titleLines = new ArrayList<SimpleAnnotation>();
  private final List<AnnotationProp> titleProps = new ArrayList<AnnotationProp>();

  public void execute() {
    try {
      render();
    } catch (RuntimeException e) {
      String msg = "RENDER ERROR " + e.getClass().getName() + ": " + e.getMessage();
      if (sim != null) {
        sim.println(msg);
      } else {
        System.out.println(msg);
      }
      throw e;
    }
  }

  private static class TableData {
    String name;
    File file;
    List<String> columns = new ArrayList<String>();
    Map<String, double[]> range = new LinkedHashMap<String, double[]>();
    double xmin = Double.MAX_VALUE;
    double xmax = -Double.MAX_VALUE;
    double ymin = Double.MAX_VALUE;
    double ymax = -Double.MAX_VALUE;
  }

  private void render() {
    if (SIM.isEmpty() || TABLE.isEmpty()) {
      throw new RuntimeException("RenderXyzTable: set sim and table in " + PROPERTIES_NAME);
    }
    List<File> csvs = new ArrayList<File>();
    File t = new File(TABLE);
    if (t.isDirectory()) {
      File[] list = t.listFiles();
      Arrays.sort(list);
      for (File f : list) {
        if (f.getName().toLowerCase().endsWith(".csv")) {
          csvs.add(f);
        }
      }
    } else if (t.isFile()) {
      csvs.add(t);
    }
    if (csvs.isEmpty()) {
      throw new RuntimeException("RenderXyzTable: no CSV at table '" + TABLE + "'");
    }
    File outDir = new File(OUT);
    if (!outDir.isDirectory() && !outDir.mkdirs()) {
      throw new RuntimeException("RenderXyzTable: cannot create out '" + OUT + "'");
    }

    sim = new Simulation(new File(SIM).getAbsolutePath());
    // Parsed after the .sim is open, so a bad entry is reported through sim.println.
    views = parseViews(setting("views", ""));
    Region region = findRegion();
    Boundary mask = MASK.isEmpty() ? null : findBoundary(region);

    Scene scene = sim.getSceneManager().createScene();
    scene.setPresentationName(SCENE);
    styleScene(scene);
    if (mask != null) {
      maskDisplayer(scene, mask);
    }
    ScalarDisplayer sd = regionDisplayer(scene, region);
    ThresholdPart box = null;

    int rendered = 0;
    for (File csv : csvs) {
      TableData data = scan(csv);
      if (box == null) {
        box = boxPart(region, data);
        sd.getInputParts().setObjects(box);
      }
      Table table = importTable(csv, data.name);
      for (String col : data.columns) {
        String[] view = views.get(data.name + ":" + col);
        if (!views.isEmpty() && view == null) {
          continue;
        }
        double[] r = data.range.get(col);
        FieldFunction ff = mapColumn(table, col, "xyz_" + data.name + "_" + col);
        ScalarDisplayQuantity q = sd.getScalarDisplayQuantity();
        // The function goes first: changing it resets a manual range.
        q.setFieldFunction(ff);
        q.setAutoRange(AutoRangeMode.NONE);
        double lo = r[0];
        double hi = r[1];
        if (lo < 0.0 && hi > 0.0) {
          double m = Math.max(-lo, hi);
          lo = -m;
          hi = m;
        } else if (lo == hi) {
          hi = lo + 1.0;
        }
        if (view != null && !view[1].isEmpty()) {
          hi = Double.parseDouble(view[1]);
          lo = -hi;
        }
        q.setRangeMin(lo);
        q.setRangeMax(hi);
        if (view != null && view.length > 2) {
          setTitle(scene, Arrays.copyOfRange(view, 2, view.length));
        } else {
          setTitle(scene, data.name + ", " + col);
        }
        String base = (view != null && !view[0].isEmpty()) ? view[0] : data.name + "_" + col;
        File png = new File(outDir, base + ".png");
        print(scene, png, data);
        sim.println("RenderXyzTable: " + png.getName() + " range " + lo + " .. " + hi);
        rendered++;
      }
    }
    sim.println("RenderXyzTable: " + rendered + " PNG(s) written, .sim not saved");
  }

  // The region named by "region"; when absent, the only region of the .sim.
  private Region findRegion() {
    Collection<Region> all = sim.getRegionManager().getRegions();
    List<String> names = new ArrayList<String>();
    for (Region r : all) {
      if (r.getPresentationName().equals(REGION)) {
        return r;
      }
      names.add(r.getPresentationName());
    }
    if (all.size() == 1) {
      return all.iterator().next();
    }
    throw new RuntimeException("RenderXyzTable: no region '" + REGION + "' among " + names);
  }

  // Cells of the region inside the X-Y box of the table: outside it interpolatePositionTable
  // extrapolates and draws stripes that are not data.
  private ThresholdPart boxPart(Region region, TableData d) {
    String def = "($$Position[0] >= " + d.xmin + " && $$Position[0] <= " + d.xmax
        + " && $$Position[1] >= " + d.ymin + " && $$Position[1] <= " + d.ymax + ") ? 1 : 0";
    FieldFunctionManager fm = sim.getFieldFunctionManager();
    String name = "xyz_inside_box";
    UserFieldFunction ff;
    if (fm.has(name)) {
      ff = (UserFieldFunction) fm.getFunction(name);
    } else {
      ff = fm.createFieldFunction();
      ff.setFunctionName(name);
      ff.setPresentationName(name);
    }
    ff.getTypeOption().setSelected(FieldFunctionTypeOption.Type.SCALAR);
    ff.setDefinition(def);
    PartManager pm = sim.getPartManager();
    Units none = sim.getUnitsManager().getUnits("");
    ThresholdPart part = pm.createThresholdPart(new NeoObjectVector(new Object[] {region}),
        new DoubleVector(new double[] {0.5, 1.5}), none, ff, 0);
    part.setPresentationName("xyz_box");
    part.setMode(ThresholdMode.BETWEEN_TAG);
    return part;
  }

  // The lookup table named COLORMAP; when the .sim lacks it, imported from <COLORMAP_DIR or the
  // macro's directory>/<COLORMAP>.colormap, as extractor/output_exporter.java does.
  private LookupTable colormap() {
    LookupTableManager mgr = sim.get(LookupTableManager.class);
    // getObject throws on a missing name, so the tables are searched by presentation name.
    LookupTable t = tableNamed(mgr, COLORMAP);
    if (t == null) {
      String rel = COLORMAP + ".colormap";
      String path = COLORMAP_DIR.isEmpty() ? resolvePath(rel) : new File(COLORMAP_DIR, rel).getAbsolutePath();
      if (path == null || !new File(path).isFile()) {
        throw new RuntimeException("RenderXyzTable: no lookup table '" + COLORMAP + "' and no file " + path);
      }
      mgr.importLookupTables(path);
      t = tableNamed(mgr, COLORMAP);
      if (t == null) {
        throw new RuntimeException("RenderXyzTable: importing " + path + " left no table '" + COLORMAP + "'");
      }
      sim.println("RenderXyzTable: colormap '" + COLORMAP + "' imported from " + path);
    }
    return t;
  }

  private static LookupTable tableNamed(LookupTableManager mgr, String name) {
    for (Object o : mgr.getObjects()) {
      if (o instanceof LookupTable && ((LookupTable) o).getPresentationName().equals(name)) {
        return (LookupTable) o;
      }
    }
    return null;
  }

  private Boundary findBoundary(Region region) {
    for (Boundary b : region.getBoundaryManager().getObjects()) {
      if (b.getPresentationName().equals(MASK)) {
        return b;
      }
    }
    throw new RuntimeException("RenderXyzTable: no boundary '" + MASK + "' in region '" + REGION + "'");
  }

  private void styleScene(Scene scene) {
    scene.setAxesVisible(false);
    scene.setBackgroundColorMode(BackgroundColorMode.SOLID);
    scene.getSolidBackgroundColor().setColor(new DoubleVector(new double[] {1.0, 1.0, 1.0}));
    for (Object p : scene.getAnnotationPropManager().getObjects()) {
      ((AnnotationProp) p).setVisible(false);
    }
  }

  private void maskDisplayer(Scene scene, Boundary b) {
    PartDisplayer pd = scene.getDisplayerManager().createPartDisplayer("xyz_mask");
    pd.setRepresentation(sim.getRepresentationManager().getDefaultFvRepresentation());
    pd.getInputParts().setQuery(null);
    pd.getInputParts().setObjects(b);
    pd.setSurface(true);
    pd.setMesh(false);
    pd.setOutline(false);
    pd.setColorMode(PartColorMode.CONSTANT);
    pd.setDisplayerColorColor(Color.GRAY);
  }

  private ScalarDisplayer regionDisplayer(Scene scene, Region region) {
    ScalarDisplayer sd = scene.getDisplayerManager().createScalarDisplayer("xyz_scalar");
    sd.setRepresentation(sim.getRepresentationManager().getDefaultFvRepresentation());
    sd.getInputParts().setQuery(null);
    sd.getInputParts().setObjects(region);
    sd.setFillMode(ScalarFillMode.NODE_SMOOTH);
    Legend legend = sd.getLegend();
    legend.setLookupTable(colormap());
    // Odd, so that zero falls inside the middle level of a signed field (SPEC 3.3).
    legend.setLevels(LEVELS);
    legend.setNumberOfLabels(5);
    legend.setLabelFormat("%.2f");
    legend.setShadow(false);
    legend.setWidth(0.6);
    legend.setPositionCoordinate(new DoubleVector(new double[] {0.2, 0.04}));
    return sd;
  }

  // One annotation per title line, stacked from the top, all at one height: the largest up to
  // TITLE_H at which the longest line, about length * TITLE_K * height wide, fits the image width.
  // Unused lines are blanked.
  private void setTitle(Scene scene, String... lines) {
    int longest = 1;
    for (String l : lines) {
      longest = Math.max(longest, l.length());
    }
    double h = Math.min(TITLE_H, (1.0 - 2.0 * TITLE_X) / (longest * TITLE_K));
    while (titleLines.size() < lines.length) {
      SimpleAnnotation a = sim.getAnnotationManager().createSimpleAnnotation();
      AnnotationProp prop = scene.getAnnotationPropManager().createPropForAnnotation(a);
      prop.setVisible(true);
      titleLines.add(a);
      titleProps.add(prop);
    }
    for (int i = 0; i < titleLines.size(); i++) {
      SimpleAnnotation a = titleLines.get(i);
      AnnotationProp prop = titleProps.get(i);
      prop.setPosition(new DoubleVector(new double[] {TITLE_X, TITLE_TOP - h * (1.4 * i + 1.0)}));
      prop.setHeight(h);
      a.setText(i < lines.length ? lines[i] : " ");
    }
  }

  // "table:column=png|a|line|line;..." -> {table:column -> [png, a, line, line...]}
  private static Map<String, String[]> parseViews(String spec) {
    Map<String, String[]> m = new LinkedHashMap<String, String[]>();
    for (String e : spec.split(";")) {
      e = e.trim();
      if (e.isEmpty()) {
        continue;
      }
      int eq = e.indexOf('=');
      if (eq < 1) {
        throw new RuntimeException("RenderXyzTable: bad views entry '" + e + "'");
      }
      String[] v = e.substring(eq + 1).split("\\|", -1);
      if (v.length < 2) {
        v = new String[] {v[0], ""};
      }
      for (int i = 0; i < v.length; i++) {
        v[i] = v[i].trim();
      }
      m.put(e.substring(0, eq).trim(), v);
    }
    return m;
  }

  // 2D camera framed on the X-Y box of the CSV plus MARGIN; looks down -z, +y up, parallel.
  private void print(Scene scene, File png, TableData d) {
    double cx = (d.xmin + d.xmax) / 2.0;
    double cy = (d.ymin + d.ymax) / 2.0;
    double half = Math.max(d.xmax - d.xmin, d.ymax - d.ymin) / 2.0 * (1.0 + MARGIN);
    double[] focal = {cx, cy, 0.0};
    double[] pos = {cx, cy, 20.0 * half};
    CurrentView view = scene.getCurrentView();
    view.setInput(new DoubleVector(focal), new DoubleVector(pos),
        new DoubleVector(new double[] {0.0, 1.0, 0.0}), half, 1, VIEW_ANGLE);
    view.setProjectionMode(VisProjectionMode.PARALLEL);
    view.setParallelScale(half);
    scene.printAndWait(png, 1, PX, PX);
    if (!png.isFile() || png.length() == 0L) {
      throw new RuntimeException("RenderXyzTable: " + png.getName() + " was not written");
    }
  }

  private Table importTable(File csv, String name) {
    TableManager mgr = sim.getTableManager();
    Object existing = mgr.hasObject(name);
    if (existing != null) {
      mgr.remove((Table) existing);
    }
    Table table = mgr.createFromFile(csv.getAbsolutePath());
    table.setPresentationName(name);
    return table;
  }

  private FieldFunction mapColumn(Table table, String column, String name) {
    FieldFunctionManager mgr = sim.getFieldFunctionManager();
    UserFieldFunction ff;
    if (mgr.has(name)) {
      ff = (UserFieldFunction) mgr.getFunction(name);
    } else {
      ff = mgr.createFieldFunction();
      ff.setFunctionName(name);
      ff.setPresentationName(name);
    }
    ff.getTypeOption().setSelected(FieldFunctionTypeOption.Type.SCALAR);
    ff.setDefinition("interpolatePositionTable(@Table(\"" + table.getPresentationName()
        + "\"), \"" + column + "\")");
    return ff;
  }

  private TableData scan(File csv) {
    TableData d = new TableData();
    String fn = csv.getName();
    d.name = fn.substring(0, fn.lastIndexOf('.'));
    d.file = csv;
    int xi = -1;
    int yi = -1;
    int zi = -1;
    String[] cols = null;
    double[] lo = null;
    double[] hi = null;
    try (BufferedReader br = new BufferedReader(new FileReader(csv))) {
      String line;
      while ((line = br.readLine()) != null) {
        if (line.startsWith("#") || line.trim().isEmpty()) {
          continue;
        }
        String[] cells = line.split(",");
        if (cols == null) {
          cols = cells;
          lo = new double[cols.length];
          hi = new double[cols.length];
          for (int j = 0; j < cols.length; j++) {
            cols[j] = cols[j].trim();
            lo[j] = Double.MAX_VALUE;
            hi[j] = -Double.MAX_VALUE;
            if (cols[j].equalsIgnoreCase("X")) {
              xi = j;
            } else if (cols[j].equalsIgnoreCase("Y")) {
              yi = j;
            } else if (cols[j].equalsIgnoreCase("Z")) {
              zi = j;
            }
          }
          if (xi < 0 || yi < 0 || zi < 0) {
            throw new RuntimeException("RenderXyzTable: " + csv + " needs X, Y and Z columns");
          }
          continue;
        }
        for (int j = 0; j < cols.length; j++) {
          double v = Double.parseDouble(cells[j].trim());
          lo[j] = Math.min(lo[j], v);
          hi[j] = Math.max(hi[j], v);
        }
        double x = Double.parseDouble(cells[xi].trim());
        double y = Double.parseDouble(cells[yi].trim());
        d.xmin = Math.min(d.xmin, x);
        d.xmax = Math.max(d.xmax, x);
        d.ymin = Math.min(d.ymin, y);
        d.ymax = Math.max(d.ymax, y);
      }
    } catch (IOException e) {
      throw new RuntimeException("RenderXyzTable: failed to read " + csv, e);
    }
    if (cols == null) {
      throw new RuntimeException("RenderXyzTable: no header in " + csv);
    }
    for (int j = 0; j < cols.length; j++) {
      if (j == xi || j == yi || j == zi) {
        continue;
      }
      if (COLUMN.isEmpty() || COLUMN.equals(cols[j])) {
        d.columns.add(cols[j]);
        d.range.put(cols[j], new double[] {lo[j], hi[j]});
      }
    }
    if (d.columns.isEmpty()) {
      throw new RuntimeException("RenderXyzTable: no scalar column to draw in " + csv);
    }
    return d;
  }

  // Read from the working directory: the .sim is named inside the file, so the simulation's
  // own directory is not known yet.
  private static Properties loadProps() {
    Properties p = new Properties();
    File f = new File(System.getProperty("user.dir"), PROPERTIES_NAME);
    if (f.isFile()) {
      try (FileReader fr = new FileReader(f)) {
        p.load(fr);
      } catch (IOException e) {
        throw new RuntimeException("RenderXyzTable: cannot read " + PROPERTIES_NAME, e);
      }
    }
    return p;
  }

  private static String setting(String name, String dflt) {
    String v = PROPS.getProperty(name);
    return (v == null || v.trim().isEmpty()) ? dflt : v.trim();
  }
}
