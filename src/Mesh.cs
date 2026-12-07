using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;

namespace Draftmark {
    internal struct Vec {
        public double X, Y, Z;
        public Vec(double x, double y, double z) { X=x; Y=y; Z=z; }
        public static Vec operator -(Vec a, Vec b) { return new Vec(a.X-b.X,a.Y-b.Y,a.Z-b.Z); }
        public double Dot(Vec b) { return X*b.X+Y*b.Y+Z*b.Z; }
        public Vec Cross(Vec b) { return new Vec(Y*b.Z-Z*b.Y, Z*b.X-X*b.Z, X*b.Y-Y*b.X); }
        public Vec Unit() { double n=Math.Sqrt(Dot(this)); return n==0 ? this : new Vec(X/n,Y/n,Z/n); }
    }
    internal class Mesh {
        struct Face {
            public Vec A,B,C,Normal;
            public Face(Vec a, Vec b, Vec c) { A=a; B=b; C=c; Normal=(b-a).Cross(c-a).Unit(); }
        }
        const int MaxFaces=2000000;
        static Vec Vertex(double x, double y, double z) {
            if (Double.IsNaN(x+y+z) || Double.IsInfinity(x+y+z)) throw new InvalidDataException("The STL contains invalid coordinates.");
            return new Vec(x,y,z);
        }
        static Vec ReadVec(BinaryReader r) { return Vertex(r.ReadSingle(),r.ReadSingle(),r.ReadSingle()); }
        static List<Face> Read(string path) {
            using (var s=File.OpenRead(path)) using (var r=new BinaryReader(s)) {
                if (s.Length>=84) {
                    s.Position=80;
                    uint count=r.ReadUInt32();
                    if (84L+50L*count==s.Length) {
                        if (count>MaxFaces) throw new InvalidDataException("Use an STL with at most two million triangles.");
                        var list=new List<Face>((int)count);
                        for(int i=0;i<count;i++) {
                            s.Position+=12;
                            list.Add(new Face(ReadVec(r),ReadVec(r),ReadVec(r)));
                            r.ReadUInt16();
                        }
                        return list;
                    }
                }
            }
            var faces=new List<Face>(); var vertices=new List<Vec>(3);
            foreach(string line in File.ReadLines(path)) {
                string t=line.Trim();
                if(!t.StartsWith("vertex",StringComparison.OrdinalIgnoreCase)) continue;
                var parts=t.Split((char[])null,StringSplitOptions.RemoveEmptyEntries);
                if(parts.Length!=4) throw new InvalidDataException("Incomplete ASCII STL vertex.");
                vertices.Add(Vertex(double.Parse(parts[1],CultureInfo.InvariantCulture),double.Parse(parts[2],CultureInfo.InvariantCulture),double.Parse(parts[3],CultureInfo.InvariantCulture)));
                if(vertices.Count==3) { faces.Add(new Face(vertices[0],vertices[1],vertices[2])); vertices.Clear(); }
                if(faces.Count>MaxFaces) throw new InvalidDataException("Use an STL with at most two million triangles.");
            }
            if(vertices.Count!=0) throw new InvalidDataException("Incomplete ASCII STL triangle.");
            return faces;
        }
        public static readonly string[] Names={"Isometric","Front","Right","Top","Rear","Left","Bottom"};
        static readonly Vec[] Eyes={new Vec(1,-1,0.82),new Vec(0,-1,0),new Vec(1,0,0),new Vec(0,0,1),new Vec(0,1,0),new Vec(-1,0,0),new Vec(0,0,-1)};
        public static void RenderViews(string path,string dir, Review r) {
            var faces=Read(path);
            if(faces.Count==0) throw new InvalidDataException("The STL contains no triangles.");
            for(int i=0;i<Names.Length;i++) using(var img=Render(faces,i))
                r.Views.Add(Library.WriteImage(dir,Names[i],img,path));
        }
        static Bitmap Render(List<Face> faces,int index) {
            const int w=1440,h=1000;
            Vec eye=Eyes[index].Unit();
            Vec upHint=Math.Abs(eye.Z)>.99 ? new Vec(0,eye.Z,0) : new Vec(0,0,1);
            Vec right=upHint.Cross(eye).Unit(), up=eye.Cross(right);
            double xmin=Double.PositiveInfinity,ymin=xmin,xmax=Double.NegativeInfinity,ymax=xmax;
            foreach(var f in faces) {
                Bounds(f.A,right,up,ref xmin,ref xmax,ref ymin,ref ymax);
                Bounds(f.B,right,up,ref xmin,ref xmax,ref ymin,ref ymax);
                Bounds(f.C,right,up,ref xmin,ref xmax,ref ymin,ref ymax);
            }
            double span=Math.Max(xmax-xmin,ymax-ymin);
            if(span<=0) throw new InvalidDataException("The STL has zero extent.");
            double scale=Math.Min(w*.79/Math.Max(xmax-xmin,span*1e-10),h*.78/Math.Max(ymax-ymin,span*1e-10));
            double cx=(xmin+xmax)/2,cy=(ymin+ymax)/2;
            int[] owner=new int[w*h], pixels=new int[w*h]; var depth=new double[w*h]; var tones=new int[faces.Count];
            for(int i=0;i<owner.Length;i++) { owner[i]=-1; depth[i]=Double.NegativeInfinity; }
            Vec light=new Vec(.25,-.55,.80).Unit();
            for(int fi=0;fi<faces.Count;fi++) {
                var f=faces[fi];
                Vec a=Project(f.A,right,up,eye,cx,cy,scale,w,h), b=Project(f.B,right,up,eye,cx,cy,scale,w,h), c=Project(f.C,right,up,eye,cx,cy,scale,w,h);
                double det=(b.Y-c.Y)*(a.X-c.X)+(c.X-b.X)*(a.Y-c.Y);
                if(Math.Abs(det)<1e-12) continue;
                int left=Math.Max(0,(int)Math.Floor(Math.Min(a.X,Math.Min(b.X,c.X)))), top=Math.Max(0,(int)Math.Floor(Math.Min(a.Y,Math.Min(b.Y,c.Y))));
                int endX=Math.Min(w-1,(int)Math.Ceiling(Math.Max(a.X,Math.Max(b.X,c.X)))),endY=Math.Min(h-1,(int)Math.Ceiling(Math.Max(a.Y,Math.Max(b.Y,c.Y))));
                double flip=f.Normal.Dot(eye)<0 ? -1 : 1;
                double lit=.53+.34*f.Normal.Dot(light)*flip+.13*Math.Abs(f.Normal.Dot(eye));
                tones[fi]=Rgb((int)(101+76*lit),(int)(126+75*lit),(int)(148+69*lit));
                for(int y=top;y<=endY;y++) {
                    double dy=y+.5-c.Y;
                    for(int x=left;x<=endX;x++) {
                        double dx=x+.5-c.X;
                        double u=((b.Y-c.Y)*dx+(c.X-b.X)*dy)/det, v=((c.Y-a.Y)*dx+(a.X-c.X)*dy)/det;
                        if(u<-.0000001 || v<-.0000001 || u+v>1.0000001) continue;
                        int k=y*w+x; double z=c.Z+u*(a.Z-c.Z)+v*(b.Z-c.Z);
                        if(z>depth[k]) { depth[k]=z; owner[k]=fi; }
                    }
                }
            }
            int bg=Rgb(249,250,248), outline=Rgb(57,78,94);
            for(int k=0;k<pixels.Length;k++) {
                int f=owner[k];
                if(f<0) { pixels[k]=bg; continue; }
                bool edge=Edge(k,k-1,f,owner,depth,faces,scale)||Edge(k,k-w,f,owner,depth,faces,scale)||
                    owner[k+1]<0||owner[k+w]<0;
                pixels[k]=edge?outline:tones[f];
            }
            var bmp=new Bitmap(w,h,PixelFormat.Format32bppRgb);
            var bits=bmp.LockBits(new Rectangle(0,0,w,h),ImageLockMode.WriteOnly,bmp.PixelFormat);
            try { Marshal.Copy(pixels,0,bits.Scan0,pixels.Length); } finally { bmp.UnlockBits(bits); }
            return bmp;
        }
        static bool Edge(int k,int neighbor,int id,int[] owner,double[] depth,List<Face> faces,double scale) {
            int other=owner[neighbor];
            return other<0 || (other!=id && (Math.Abs(faces[id].Normal.Dot(faces[other].Normal))<.84 || Math.Abs(depth[k]-depth[neighbor])*scale>5));
        }
        static int Rgb(int r,int g,int b) { return (r<<16)|(g<<8)|b; }
        static void Bounds(Vec p,Vec right,Vec up,ref double xmin,ref double xmax,ref double ymin,ref double ymax) {
            double x=p.Dot(right),y=p.Dot(up);
            xmin=Math.Min(xmin,x);xmax=Math.Max(xmax,x);ymin=Math.Min(ymin,y);ymax=Math.Max(ymax,y);
        }
        static Vec Project(Vec p,Vec right,Vec up,Vec eye,double cx,double cy,double scale,int w,int h) {
            return new Vec((p.Dot(right)-cx)*scale+w*.5,h*.5-(p.Dot(up)-cy)*scale,p.Dot(eye));
        }
    }
}
