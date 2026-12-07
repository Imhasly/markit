using System;
using System.Collections.Generic;
using System.Collections.Specialized;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;
using System.Windows.Forms;

namespace Draftmark {
    internal class Packet {
        public string DirectoryPath, Brief, Archive;
        public List<string> Files=new List<string>();
    }
    internal static class Exporter {
        public static Packet Write(Review review,string root) {
            Directory.CreateDirectory(root);
            string suffix=DateTime.Now.ToString("yyyy-MM-dd HH-mm-ss")+" "+Guid.NewGuid().ToString("N").Substring(0,5);
            string name=Library.SafeName(review.Title)+" "+suffix;
            string stage=Path.Combine(root,".export-"+Guid.NewGuid().ToString("N"));
            string folder=Path.Combine(root,name);
            Directory.CreateDirectory(stage);
            var packet=new Packet { DirectoryPath=folder,Archive=Path.Combine(folder,"Complete review.zip") };
            var brief=new StringBuilder();
            brief.AppendLine("CAD CHANGE REQUEST").AppendLine(review.Title).AppendLine("Source: "+review.Source)
                .AppendLine("Review ID: "+review.Id).AppendLine("Captured: "+review.Created).AppendLine();
            if(!String.IsNullOrWhiteSpace(review.Instructions)) brief.AppendLine("Overall instructions").AppendLine(review.Instructions).AppendLine();
            brief.AppendLine("Use the numbered marks and their matching view images to revise the CAD. Positions below are percentages from the top-left of the original view.").AppendLine();
            try {
                for(int i=0;i<review.Views.Count;i++) {
                    var v=review.Views[i];
                    string file=(i+1).ToString("00")+" - "+Library.SafeName(v.Name).Substring(9)+".png";
                    brief.AppendLine(file);
                    if(!String.IsNullOrEmpty(v.Source) && v.Source!=review.Source) brief.AppendLine("View source: "+v.Source);
                    using(var input=Library.ReadImage(Path.Combine(Library.Folder(review),v.Image))) {
                        if(v.Marks.Count==0) brief.AppendLine("Reference view.");
                        foreach(var m in v.Marks) {
                            var first=m.Points.First();var last=m.Points.Last();
                            string position=Position(first,input);
                            if(m.Points.Count>1) position+=" to "+Position(last,input);
                            brief.AppendLine("#"+m.Number+" "+m.Kind+" ["+m.Color+"] ("+position+"): "+(String.IsNullOrWhiteSpace(m.Text)?"See visual markup.":m.Text));
                        }
                        DrawView(input,review,v,i,Path.Combine(stage,file));
                    }
                    brief.AppendLine();packet.Files.Add(Path.Combine(folder,file));
                }
                packet.Brief=brief.ToString();
                File.WriteAllText(Path.Combine(stage,"Change request.txt"),packet.Brief,new UTF8Encoding(true));
                packet.Files.Add(Path.Combine(folder,"Change request.txt"));
                using(var zip=ZipFile.Open(Path.Combine(stage,"Complete review.zip"),ZipArchiveMode.Create))
                    foreach(var file in packet.Files) zip.CreateEntryFromFile(Path.Combine(stage,Path.GetFileName(file)),Path.GetFileName(file),CompressionLevel.Fastest);
                Directory.Move(stage,folder);return packet;
            } finally {
                if(Directory.Exists(stage)) { foreach(var f in Directory.GetFiles(stage)) File.Delete(f);Directory.Delete(stage); }
            }
        }
        static string Position(float[] p,Bitmap img) {
            return String.Format(CultureInfo.InvariantCulture,"{0:0.#}%, {1:0.#}%",100*p[0]/img.Width,100*p[1]/img.Height);
        }
        static void DrawView(Bitmap input,Review review,Sheet v,int index,string file) {
            // Keep the source resolution. Wide margins give even a narrow snip a readable caption.
            int width=Math.Max(680,input.Width),header=Math.Max(64,Math.Min(148,width/18)),x=(width-input.Width)/2;
            var notes=v.Marks;
            int line=Math.Max(40,header/2),visible=Math.Min(notes.Count,4096/line);
            int footer=notes.Count==0?0:(visible+1)*line+14;
            using(var image=new Bitmap(width,input.Height+header+footer,PixelFormat.Format24bppRgb))
            using(var g=Graphics.FromImage(image)) {
                g.Clear(UI.Paper);
                using(var bg=new SolidBrush(UI.Navy)) g.FillRectangle(bg,0,0,width,header);
                using(var font=new Font("Segoe UI",header*.38f,FontStyle.Bold,GraphicsUnit.Pixel))
                using(var small=new Font("Segoe UI",header*.22f,FontStyle.Regular,GraphicsUnit.Pixel))
                using(var pale=new SolidBrush(UI.Mint))
                using(var fmt=new StringFormat { Trimming=StringTrimming.EllipsisCharacter,FormatFlags=StringFormatFlags.NoWrap }) {
                    g.DrawString(v.Name,font,Brushes.White,new RectangleF(header*.3f,header*.08f,width-header*3,header*.55f),fmt);
                    g.DrawString(review.Title,small,pale,new RectangleF(header*.34f,header*.63f,width-header*3,header*.34f),fmt);
                    fmt.Alignment=StringAlignment.Far;
                    g.DrawString("VIEW "+(index+1).ToString("00")+" / "+review.Views.Count.ToString("00"),small,pale,new RectangleF(width-header*2.7f,header*.37f,header*2.4f,header*.4f),fmt);
                }
                g.TranslateTransform(x,header);g.DrawImageUnscaled(input,0,0);
                g.SetClip(new Rectangle(Point.Empty,input.Size));
                Ink.DrawSheet(g,v.Marks,input.Size,0);
                g.ResetTransform();g.ResetClip();
                if(footer>0) {
                    int top=header+input.Height+6;
                    using(var font=new Font("Segoe UI",line*.51f,FontStyle.Regular,GraphicsUnit.Pixel))
                    using(var bold=new Font("Segoe UI",line*.51f,FontStyle.Bold,GraphicsUnit.Pixel))
                    using(var ink=new SolidBrush(UI.Navy))
                    using(var muted=new SolidBrush(UI.Muted))
                    using(var fmt=new StringFormat {Trimming=StringTrimming.EllipsisCharacter,FormatFlags=StringFormatFlags.NoWrap,LineAlignment=StringAlignment.Center}) {
                        string heading=visible<notes.Count?"Changes · "+(notes.Count-visible)+" more in Change request.txt":"Changes on this view";
                        g.DrawString(heading,bold,muted,new RectangleF(18,top,width-36,line),fmt);
                        for(int i=0;i<visible;i++) {
                            var m=notes[i];float y=top+(i+1)*line,diameter=line*.79f;
                            string text=m.Kind+(String.IsNullOrWhiteSpace(m.Text)?"":"   ·   "+m.Text.Replace("\r"," ").Replace("\n"," "));
                            UI.Badge(g,new RectangleF(20,y+(line-diameter)/2,diameter,diameter),m);
                            g.DrawString(text,font,ink,new RectangleF(34+diameter,y,width-54-diameter,line),fmt);
                        }
                    }
                }
                image.Save(file,ImageFormat.Png);
            }
        }
        public static void ShowResult(Form parent,Packet p) {
            using(var f=new Form {Text="Export review",StartPosition=FormStartPosition.CenterParent,FormBorderStyle=FormBorderStyle.FixedDialog,ShowInTaskbar=false,
                MaximizeBox=false,MinimizeBox=false,ClientSize=new Size(508,252),BackColor=UI.Paper,Font=UI.Normal}) {
                var title=UI.Label("Review ready for ChatGPT",UI.Heading,UI.Navy);title.SetBounds(18,15,470,35);f.Controls.Add(title);
                var meta=UI.Label((p.Files.Count-1)+" annotated view images and one written change request",UI.Bold,UI.Accent);meta.SetBounds(20,56,470,26);f.Controls.Add(meta);
                var help=UI.Label("Copy the files, then paste into your chat. You can also open the export folder and attach the PNGs and text file together.",UI.Normal,UI.Muted);
                help.SetBounds(20,90,468,62);f.Controls.Add(help);
                var copy=UI.Button("Copy files",()=>{ var files=new StringCollection();files.AddRange(p.Files.ToArray());Clipboard.SetFileDropList(files);help.Text="Files copied. Paste into the chat, or drag the files from the export folder."; },UI.Accent,Color.White,120);
                copy.Location=new Point(20,178);f.Controls.Add(copy);
                var open=UI.Button("Open folder",()=>Process.Start(new ProcessStartInfo("explorer.exe","\""+p.DirectoryPath+"\"") { UseShellExecute=true }),UI.Field,UI.Navy,115);
                open.Location=new Point(148,178);f.Controls.Add(open);
                var brief=UI.Button("Copy brief",()=>{Clipboard.SetText(p.Brief);help.Text="Written change request copied. Attach the view images alongside it.";},UI.Field,UI.Navy,104);
                brief.Location=new Point(271,178);f.Controls.Add(brief);
                var done=UI.Button("Done",()=>f.Close(),Color.White,UI.Navy,80);done.Location=new Point(396,178);f.Controls.Add(done);
                f.CancelButton=done;f.ShowDialog(parent);
            }
        }
    }
}
