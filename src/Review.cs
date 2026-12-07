using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Text;
using System.Web.Script.Serialization;

namespace Draftmark {
    public class Mark {
        public string Kind { get; set; }
        public string Color { get; set; }
        public float Width { get; set; }
        public int Number { get; set; }
        public string Text { get; set; }
        public List<float[]> Points { get; set; }
        public Mark() { Points = new List<float[]>(); Text = ""; }
        public override string ToString() { return "#"+Number+" "+Kind+(String.IsNullOrWhiteSpace(Text)?"":" · "+Text); }
        public Mark Copy() {
            var copy = (Mark)MemberwiseClone();
            copy.Points = Points.Select(p => (float[])p.Clone()).ToList();
            return copy;
        }
    }
    public class Sheet {
        public string Name { get; set; }
        public string Image { get; set; }
        public string Source { get; set; }
        public List<Mark> Marks { get; set; }
        public Sheet() { Marks = new List<Mark>(); }
    }
    public class Review {
        public int Format { get; set; }
        public string Id { get; set; }
        public string Title { get; set; }
        public string Source { get; set; }
        public string Created { get; set; }
        public string Instructions { get; set; }
        public int NextNumber { get; set; }
        public List<Sheet> Views { get; set; }
        public Review() { Format = 1; NextNumber = 1; Views = new List<Sheet>(); Instructions = ""; }
        public override string ToString() { return Title; }
    }
    internal static class Library {
        public static string Home = AppDomain.CurrentDomain.BaseDirectory;
        // What MarkIt saves is kept in Documents\Productivity Tools\MarkIt, not beside the program. The editor works the
        // same folder out (saved_files in studio/server.py). MARKIT_FILES gives both another folder, with its full path.
        public static string Files = String.IsNullOrEmpty(Environment.GetEnvironmentVariable("MARKIT_FILES")) ? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments), "Productivity Tools", "MarkIt") : Environment.GetEnvironmentVariable("MARKIT_FILES");
        public static string Root { get { return Path.Combine(Files, "Reviews"); } }
        public static string Folder(Review r) { return Path.Combine(Root, r.Id); }
        public static JavaScriptSerializer Json() { return new JavaScriptSerializer { MaxJsonLength = 64 * 1024 * 1024, RecursionLimit = 64 }; }
        public static void AtomicText(string file, string text) {
            string tmp = file + "." + Guid.NewGuid().ToString("N") + ".tmp";
            try {
                File.WriteAllText(tmp, text, new UTF8Encoding(false));
                if (File.Exists(file)) File.Replace(tmp, file, null);
                else File.Move(tmp, file);
            } finally { if (File.Exists(tmp)) File.Delete(tmp); }
        }
        public static void Save(Review r) {
            AtomicText(Path.Combine(Folder(r), "review.json"), Json().Serialize(r));
        }
        public static IEnumerable<string> Ids() {
            Directory.CreateDirectory(Root);
            return Directory.GetDirectories(Root).Select(Path.GetFileName)
                .Where(id => !id.StartsWith(".") && File.Exists(Path.Combine(Root, id, "review.json")))
                .OrderByDescending(id => id, StringComparer.Ordinal);
        }
        public static Review Load(string id) {
            if (Path.GetFileName(id) != id) throw new InvalidDataException("Invalid review identifier.");
            var r = Json().Deserialize<Review>(File.ReadAllText(Path.Combine(Root, id, "review.json")));
            if (r == null || r.Format != 1 || r.Id != id || r.Views == null) throw new InvalidDataException("Unrecognized review format.");
            foreach (var v in r.Views) if (String.IsNullOrEmpty(v.Image) || Path.GetFileName(v.Image) != v.Image) throw new InvalidDataException("Invalid view image.");
            return r;
        }
        public static Bitmap ReadImage(string path) {
            using (var input = Image.FromFile(path)) {
                if ((long)input.Width * input.Height > 90000000) throw new InvalidDataException("Please crop this image below 90 megapixels.");
                var image = new Bitmap(input.Width, input.Height, PixelFormat.Format24bppRgb);
                using (var g = Graphics.FromImage(image)) { g.Clear(System.Drawing.Color.White); g.DrawImage(input, 0, 0, input.Width, input.Height); }
                return image;
            }
        }
        public static Sheet WriteImage(string dir, string label, Bitmap image, string source) {
            string name = Guid.NewGuid().ToString("N") + ".png";
            image.Save(Path.Combine(dir, name), ImageFormat.Png);
            return new Sheet { Name = label, Image = name, Source = source };
        }
        public static Review Create(string title, string source, Action<string, Review> populate) {
            Directory.CreateDirectory(Root);
            string id = DateTime.UtcNow.ToString("yyyyMMdd-HHmmss-fffffff") + "-" + Guid.NewGuid().ToString("N").Substring(0, 8);
            var r = new Review { Id = id, Title = title, Source = source, Created = DateTime.UtcNow.ToString("o") };
            string staging = Path.Combine(Root, ".pending-" + id);
            Directory.CreateDirectory(staging);
            try {
                populate(staging, r);
                if (r.Views.Count == 0) throw new InvalidDataException("Add at least one CAD view.");
                File.WriteAllText(Path.Combine(staging, "review.json"), Json().Serialize(r), new UTF8Encoding(false));
                Directory.Move(staging, Folder(r));
                return r;
            } finally {
                if (Directory.Exists(staging)) {
                    foreach (string file in Directory.GetFiles(staging)) File.Delete(file);
                    Directory.Delete(staging);
                }
            }
        }
        public static Review Import(string[] inputs, string title, string source) {
            if (inputs.Length == 0) throw new ArgumentException("Select an STL, an Onshape tab link, or one or more images.");
            if (inputs.Length == 1 && inputs[0].StartsWith("https://", StringComparison.OrdinalIgnoreCase))
                return Onshape.Import(inputs[0], title);
            var paths = inputs.Select(Path.GetFullPath).ToArray();
            bool hasMesh = paths.Any(p => Path.GetExtension(p).Equals(".stl", StringComparison.OrdinalIgnoreCase));
            if (hasMesh && paths.Length != 1) throw new InvalidDataException("Import one STL per review, or select a set of images.");
            return Create(title ?? Path.GetFileNameWithoutExtension(paths[0]), source ?? (paths.Length == 1 ? paths[0] : "Imported image set"), (dir, r) => {
                if (hasMesh) { Mesh.RenderViews(paths[0], dir, r); return; }
                foreach (string path in paths) using (var img = ReadImage(path))
                    r.Views.Add(WriteImage(dir, Path.GetFileNameWithoutExtension(path), img, path));
            });
        }
        public static string SafeName(string name) {
            var s = new string((name ?? "").Select(c => Path.GetInvalidFileNameChars().Contains(c) ? '-' : c).ToArray()).Trim().TrimEnd('.');
            return "Review - " + (s.Length == 0 ? "Untitled" : s.Substring(0, Math.Min(s.Length, 65)));
        }
    }
}
