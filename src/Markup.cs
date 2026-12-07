using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Linq;
using System.Windows.Forms;

namespace Draftmark {
    internal static class Ink {
        public static PointF P(float[] p) { return new PointF(p[0],p[1]); }
        public static RectangleF Box(PointF a,PointF b) { return RectangleF.FromLTRB(Math.Min(a.X,b.X),Math.Min(a.Y,b.Y),Math.Max(a.X,b.X),Math.Max(a.Y,b.Y)); }
        public static RectangleF BadgeBounds(Mark m,Size size,float minimum=0,Graphics g=null) {
            float d=Math.Min(Math.Min(size.Width,size.Height),Math.Max(minimum,Math.Min(size.Width,size.Height)*.047f));
            float[] p=m.Points[0];float x=p[0]-d*.5f,y=p[1]-d*.5f;
            if(m.Kind!="Pin") {x=p[0]-d*.82f;y=p[1]-d*.82f;}
            if(m.Kind=="Text" && g!=null) {
                var label=LabelBounds(m,g,size,minimum);x=label.X+m.Width;y=label.Y+m.Width;
            }
            return new RectangleF(Math.Max(0,Math.Min(size.Width-d,x)),Math.Max(0,Math.Min(size.Height-d,y)),d,d);
        }
        public static RectangleF Bounds(Mark m, Graphics g, Size size) {
            var pts=m.Points;
            if(m.Kind=="Pin") return BadgeBounds(m,size);
            if(m.Kind=="Text") return LabelBounds(m,g,size);
            return RectangleF.FromLTRB(pts.Min(p=>p[0]),pts.Min(p=>p[1]),pts.Max(p=>p[0]),pts.Max(p=>p[1]));
        }
        static Font FontFor(float px) { return new Font("Segoe UI",Math.Max(.1f,px),FontStyle.Bold,GraphicsUnit.Pixel); }
        static RectangleF LabelBounds(Mark m,Graphics g,Size size,float minimum=0) {
            float w=m.Width,pad=w*1.6f;
            float badge=Math.Min(Math.Min(size.Width,size.Height),Math.Max(minimum,Math.Min(size.Width,size.Height)*.047f));
            float available=Math.Min(size.Width,Math.Max(w*18,size.Width*.46f));
            using(var f=FontFor(w*4.8f)) {
                var s=g.MeasureString(m.Text,f,(int)Math.Max(1,available-badge-3*pad));
                float width=Math.Min(available,s.Width+badge+3*pad+1),height=Math.Min(size.Height,Math.Max(badge,s.Height)+2*pad+1);
                return new RectangleF(Math.Max(0,Math.Min(m.Points[0][0],size.Width-width)), Math.Max(0,Math.Min(m.Points[0][1],size.Height-height)),width,height);
            }
        }
        public static Dictionary<Mark,RectangleF> PlaceBadges(Graphics g,IEnumerable<Mark> marks,Size size,float minimumBadge) {
            var placed=new Dictionary<Mark,RectangleF>();
            foreach(var m in marks) {
                var home=BadgeBounds(m,size,minimumBadge,g);var chosen=home;
                for(int ring=1;ring<=5 && placed.Values.Any(b=>b.IntersectsWith(chosen));ring++) {
                    bool found=false;
                    for(int i=0;i<ring*8;i++) {
                        double angle=i*Math.PI/(ring*4);
                        chosen.X=Math.Max(0,Math.Min(size.Width-home.Width,home.X+(float)Math.Cos(angle)*ring*home.Width*1.13f));
                        chosen.Y=Math.Max(0,Math.Min(size.Height-home.Height,home.Y+(float)Math.Sin(angle)*ring*home.Height*1.13f));
                        if(!placed.Values.Any(b=>b.IntersectsWith(chosen))) {found=true;break;}
                    }
                    if(found)break;
                }
                placed.Add(m,chosen);
            }
            return placed;
        }
        public static Dictionary<Mark,RectangleF> DrawSheet(Graphics g,List<Mark> marks,Size size,float minimumBadge,Mark focus=null) {
            var placed=PlaceBadges(g,marks,size,minimumBadge);
            foreach(var m in marks) if(m!=focus) DrawShape(g,m,size,minimumBadge);
            if(focus!=null && placed.ContainsKey(focus)) DrawShape(g,focus,size,minimumBadge);
            foreach(var m in marks) {
                var rect=placed[m];var home=BadgeBounds(m,size,minimumBadge,g);
                if(rect.Location==home.Location)continue;
                PointF label=new PointF(rect.X+rect.Width/2,rect.Y+rect.Height/2),anchor=P(m.Points[0]);
                using(var line=new Pen(Color.White,rect.Height*.13f))g.DrawLine(line,label,anchor);
                using(var line=new Pen(ColorTranslator.FromHtml(m.Color),rect.Height*.057f))g.DrawLine(line,label,anchor);
            }
            foreach(var m in marks) UI.Badge(g,placed[m],m);
            return placed;
        }
        static void DrawShape(Graphics g, Mark m, Size size,float minimumBadge) {
            if(m.Points.Count==0) return;
            g.SmoothingMode=SmoothingMode.AntiAlias;
            var c=ColorTranslator.FromHtml(m.Color);
            float w=m.Width;
            using(var pen=new Pen(c,w)) using(var fill=new SolidBrush(c)) {
                pen.StartCap=pen.EndCap=LineCap.Round; pen.LineJoin=LineJoin.Round;
                PointF a=P(m.Points[0]),b=P(m.Points[m.Points.Count-1]); var rect=Box(a,b);
                if(m.Kind=="Text") {
                    rect=LabelBounds(m,g,size,minimumBadge); g.FillRectangle(Brushes.White,rect);
                    using(var edge=new Pen(c,Math.Max(.25f,w*.55f))) g.DrawRectangle(edge,rect.X,rect.Y,rect.Width,rect.Height);
                    rect.Inflate(-w*1.6f,-w*1.6f);
                    float offset=Ink.BadgeBounds(m,size,minimumBadge,g).Width+w*1.6f;
                    rect.X+=offset;rect.Width=Math.Max(1,rect.Width-offset);
                    using(var f=FontFor(w*4.8f)) g.DrawString(m.Text,f,fill,rect);
                } else if(m.Kind=="Highlight" || m.Kind=="Box") {
                    if(m.Kind=="Highlight") using(var wash=new SolidBrush(Color.FromArgb(54,c))) g.FillRectangle(wash,rect);
                    g.DrawRectangle(pen,rect.X,rect.Y,rect.Width,rect.Height);
                }
                else if(m.Kind=="Ellipse") g.DrawEllipse(pen,rect);
                else if(m.Kind=="Pen") {
                    if(m.Points.Count>1) g.DrawLines(pen,m.Points.Select(P).ToArray());
                    else g.FillEllipse(fill,a.X-w/2,a.Y-w/2,w,w);
                } else if(m.Kind=="Arrow") {
                    double angle=Math.Atan2(b.Y-a.Y,b.X-a.X);
                    float length=(float)Math.Sqrt((a.X-b.X)*(a.X-b.X)+(a.Y-b.Y)*(a.Y-b.Y));
                    float head=Math.Min(length*.55f,w*4.6f),wing=head*.5f;
                    var basePt=new PointF(b.X-head*(float)Math.Cos(angle),b.Y-head*(float)Math.Sin(angle));
                    g.DrawLine(pen,a,basePt);
                    g.FillPolygon(fill,new[]{b,new PointF(basePt.X-wing*(float)Math.Sin(angle),basePt.Y+wing*(float)Math.Cos(angle)),new PointF(basePt.X+wing*(float)Math.Sin(angle),basePt.Y-wing*(float)Math.Cos(angle))});
                }
            }
        }
    }
    internal class Editor : Control {
        public Review Review; public Sheet Sheet; public Bitmap Photo;
        public string Tool="Pin", FixedColor; public float Weight=1;
        public string NewColor { get {return FixedColor??UI.InkColors[((Review==null?1:Review.NextNumber)-1)%UI.InkColors.Length];} }
        public Mark Selected;
        public Mark Hovered;
        public Action Changed,Selection,ZoomChanged,HoverChanged,SelectTool;
        public Func<string,string,string> Ask;
        public float Zoom=1;
        public bool Gesturing { get { return drawing!=null || moving!=null || panning; } }
        PointF pan,anchor,startPan; Point startMouse;
        Mark drawing,moving,original;
        int handle=-1;
        bool panning;
        List<Mark> beforeMove;
        class History { public List<List<Mark>> Undo=new List<List<Mark>>(),Redo=new List<List<Mark>>(); }
        readonly Dictionary<Sheet,History> histories=new Dictionary<Sheet,History>();
        public Editor() {
            SetStyle(ControlStyles.AllPaintingInWmPaint|ControlStyles.UserPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.ResizeRedraw|ControlStyles.Selectable,true);
            BackColor=UI.Field; TabStop=true; AccessibleName="CAD markup canvas";
        }
        public void ClearHistory() { histories.Clear(); }
        public void ShowSheet(Review r,Sheet s,Bitmap image) {
            CancelGesture(); if(Photo!=null) Photo.Dispose();
            Review=r; Sheet=s; Photo=image; Selected=null;Hovered=null; Fit();
        }
        protected override void Dispose(bool disposing) { if(disposing && Photo!=null) Photo.Dispose(); base.Dispose(disposing); }
        float ImageScale { get { return Photo==null?1:Math.Max(.001f,Math.Min(Math.Max(1,Width-48)/(float)Photo.Width,Math.Max(1,Height-44)/(float)Photo.Height)*Zoom); } }
        RectangleF Frame { get { float s=ImageScale,w=Photo.Width*s,h=Photo.Height*s; return new RectangleF((Width-w)/2+pan.X,(Height-h)/2+pan.Y,w,h); } }
        PointF Model(Point p) { var f=Frame; return new PointF((p.X-f.X)/ImageScale,(p.Y-f.Y)/ImageScale); }
        PointF Clamped(Point p) { var a=Model(p); return new PointF(Math.Max(0,Math.Min(Photo.Width-1,a.X)),Math.Max(0,Math.Min(Photo.Height-1,a.Y))); }
        public void Fit() { Zoom=1;pan=PointF.Empty;Invalidate(); if(ZoomChanged!=null) ZoomChanged(); }
        public void ZoomBy(float ratio,Point at) {
            if(Photo==null) return;
            float old=Zoom; Zoom=Math.Max(.4f,Math.Min(10,Zoom*ratio)); ratio=Zoom/old;
            pan=new PointF((pan.X+Width/2f-at.X)*ratio-Width/2f+at.X,(pan.Y+Height/2f-at.Y)*ratio-Height/2f+at.Y);
            Invalidate(); if(ZoomChanged!=null) ZoomChanged();
        }
        protected override void OnMouseWheel(MouseEventArgs e) { if(!Gesturing) ZoomBy(e.Delta>0?1.2f:1/1.2f,e.Location); }
        protected override void OnPaint(PaintEventArgs e) {
            var g=e.Graphics; g.Clear(UI.Field);
            using(var dots=new SolidBrush(Color.FromArgb(204,211,213)))
                for(int y=10;y<Height;y+=16) for(int x=10;x<Width;x+=16) g.FillRectangle(dots,x,y,1,1);
            if(Photo==null) {
                TextRenderer.DrawText(g,"Import CAD or snip a view to begin",UI.Heading,ClientRectangle,UI.Muted,TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter);
                return;
            }
            var f=Frame;
            using(var shadow=new SolidBrush(Color.FromArgb(28,50,60,65))) g.FillRectangle(shadow,f.X+2,f.Y+3,f.Width,f.Height);
            g.InterpolationMode=InterpolationMode.HighQualityBicubic;
            g.DrawImage(Photo,f);
            using(var border=new Pen(UI.Line)) g.DrawRectangle(border,f.X,f.Y,f.Width,f.Height);
            var state=g.Save();
            g.TranslateTransform(f.X,f.Y);g.ScaleTransform(ImageScale,ImageScale);
            g.SetClip(new Rectangle(Point.Empty,Photo.Size),CombineMode.Intersect);
            var focus=Hovered??Selected;
            float badge=25/ImageScale;
            List<Mark> visible=Sheet.Marks;
            if(drawing!=null) {visible=new List<Mark>(visible);visible.Add(drawing);}
            var badges=Ink.DrawSheet(g,visible,Photo.Size,badge,focus);
            if(focus!=null) {
                Color ink=ColorTranslator.FromHtml(focus.Color);
                var ring=badges[focus];ring.Inflate(3/ImageScale,3/ImageScale);
                using(var pen=new Pen(ink,2/ImageScale)) g.DrawEllipse(pen,ring);
                if(Selected==focus && Tool=="Select") {
                    var bounds=Ink.Bounds(focus,g,Photo.Size);bounds.Inflate(4/ImageScale,4/ImageScale);
                    using(var pen=new Pen(ink,1/ImageScale)) {
                        pen.DashStyle=DashStyle.Dash;
                        if(focus.Kind!="Pin") g.DrawRectangle(pen,bounds.X,bounds.Y,bounds.Width,bounds.Height);
                    }
                    if(Resizable(focus)) foreach(var p in focus.Points) {
                        var handleBox=new RectangleF(p[0]-3/ImageScale,p[1]-3/ImageScale,6/ImageScale,6/ImageScale);
                        g.FillRectangle(Brushes.White,handleBox);using(var pen=new Pen(ink,1/ImageScale)) g.DrawRectangle(pen,handleBox.X,handleBox.Y,handleBox.Width,handleBox.Height);
                    }
                }
            }
            g.Restore(state);
        }
        static bool Resizable(Mark m) { return m.Kind=="Highlight" || m.Kind=="Box" || m.Kind=="Ellipse" || m.Kind=="Arrow"; }
        History Current { get { if(!histories.ContainsKey(Sheet)) histories.Add(Sheet,new History());return histories[Sheet]; } }
        List<Mark> Snapshot() { return Sheet.Marks.Select(m=>m.Copy()).ToList(); }
        void Remember(List<Mark> state) { var h=Current;h.Undo.Add(state);if(h.Undo.Count>48) h.Undo.RemoveAt(0); h.Redo.Clear(); }
        void Notify() { Hovered=null;Invalidate(); if(Changed!=null) Changed(); }
        public void Undo(bool redo) {
            if(Sheet==null||Gesturing) return;
            var h=Current;var take=redo?h.Redo:h.Undo;var put=redo?h.Undo:h.Redo;
            if(take.Count==0) return;
            put.Add(Snapshot());Sheet.Marks=take[take.Count-1];take.RemoveAt(take.Count-1);Selected=null;Notify();
        }
        public void DeleteSelected() { if(Selected==null||Gesturing) return; Remember(Snapshot());Sheet.Marks.Remove(Selected);Selected=null;Notify(); }
        public void EditMark(Mark m) {
            if(m==null||Ask==null||Gesturing) return;
            string value=Ask("Change #"+m.Number+" · "+m.Kind,m.Text);
            if(value==null || (m.Kind=="Text" && String.IsNullOrWhiteSpace(value)) || value==m.Text) return;
            Remember(Snapshot());m.Text=value;Selected=m;Notify();
        }
        public void SetColor(string color) {
            if(Selected==null) {FixedColor=color;return;}
            if(!Gesturing && color!=null && Selected.Color!=color) { Remember(Snapshot()); Selected.Color=color; Notify(); }
        }
        public void SelectMark(Mark m) { Selected=m; Invalidate(); if(Selection!=null) Selection(); }
        public void Reveal(Mark m) {
            if(m!=null && Photo!=null) using(var g=CreateGraphics()) {
                var badge=Ink.PlaceBadges(g,Sheet.Marks,Photo.Size,25/ImageScale)[m];var f=Frame;
                float x=f.X+(badge.X+badge.Width/2)*ImageScale,y=f.Y+(badge.Y+badge.Height/2)*ImageScale;
                if(x<16||x>Width-16||y<16||y>Height-16) pan=new PointF(pan.X+Width/2f-x,pan.Y+Height/2f-y);
            }
            SetHover(null);SelectMark(m);
        }
        public void SetHover(Mark m) {if(Hovered==m)return;Hovered=m;Invalidate();if(HoverChanged!=null)HoverChanged();}
        Mark BadgeAt(PointF point) {
            using(var g=CreateGraphics()) {
                var placed=Ink.PlaceBadges(g,Sheet.Marks,Photo.Size,25/ImageScale);
                return Sheet.Marks.LastOrDefault(m=>placed[m].Contains(point));
            }
        }
        Mark Hit(PointF point) {
            Mark badge=BadgeAt(point);if(badge!=null)return badge;
            using(var g=CreateGraphics()) foreach(var m in Enumerable.Reverse(Sheet.Marks)) {
                var box=Ink.Bounds(m,g,Photo.Size);
                float tol=6/ImageScale+m.Width/2; box.Inflate(tol,tol);
                if(!box.Contains(point)) continue;
                if(m.Kind!="Arrow" && m.Kind!="Pen") return m;
                for(int i=0;i<m.Points.Count;i++) {
                    PointF a=Ink.P(m.Points[i]),b=Ink.P(m.Points[Math.Max(0,i-1)]);
                    float dx=b.X-a.X,dy=b.Y-a.Y,len=dx*dx+dy*dy;
                    float t=len==0?0:Math.Max(0,Math.Min(1,((point.X-a.X)*dx+(point.Y-a.Y)*dy)/len));
                    dx=a.X+t*dx-point.X;dy=a.Y+t*dy-point.Y;if(dx*dx+dy*dy<=tol*tol) return m;
                }
            }
            return null;
        }
        protected override void OnMouseDown(MouseEventArgs e) {
            base.OnMouseDown(e);Focus();
            if(Photo==null||Gesturing) return;
            if(e.Button==MouseButtons.Middle || (Tool=="Pan" && e.Button==MouseButtons.Left)) {
                panning=true;startMouse=e.Location;startPan=pan;Capture=true;return;
            }
            if(e.Button!=MouseButtons.Left || !Frame.Contains(e.Location)) return;
            anchor=Clamped(e.Location);
            var badgeHit=BadgeAt(anchor);
            if(Tool!="Select" && badgeHit!=null) {if(SelectTool!=null)SelectTool();SelectMark(badgeHit);return;}
            if(Tool=="Select") {
                Mark m=Hit(anchor);SelectMark(m);if(m==null) return;
                if(e.Clicks==2) { EditMark(m);return; }
                original=m.Copy();beforeMove=Snapshot();moving=m;handle=-1;
                if(Resizable(m)) for(int i=0;i<2;i++)
                    if(Math.Abs(m.Points[i][0]-anchor.X)<7/ImageScale && Math.Abs(m.Points[i][1]-anchor.Y)<7/ImageScale) handle=i;
                Capture=true;return;
            }
            var mark=new Mark { Kind=Tool, Number=Review.NextNumber, Color=NewColor, Width=Math.Max(.2f,Math.Min(Photo.Width,Photo.Height)/180f)*Weight };
            mark.Points.Add(new[]{anchor.X,anchor.Y});
            if(Tool=="Text"||Tool=="Pin") {
                string note=Ask(Tool=="Text"?"Place text on this view":"Change request #"+mark.Number,"");
                if(note==null || (Tool=="Text" && String.IsNullOrWhiteSpace(note))) return;
                mark.Text=note; Commit(mark);return;
            }
            if(Tool!="Pen") mark.Points.Add(new[]{anchor.X,anchor.Y});
            drawing=mark;Selected=null;Capture=true;Invalidate();
        }
        void Commit(Mark m) {
            Remember(Snapshot());Sheet.Marks.Add(m);Review.NextNumber++;Selected=m;Notify();
        }
        protected override void OnMouseMove(MouseEventArgs e) {
            base.OnMouseMove(e);
            if(panning) { pan=new PointF(startPan.X+e.X-startMouse.X,startPan.Y+e.Y-startMouse.Y);Invalidate();return; }
            if(drawing==null && moving==null) {
                if(Photo!=null) SetHover(Frame.Contains(e.Location)?Hit(Model(e.Location)):null);return;
            }
            var p=Clamped(e.Location);
            if(moving!=null) {
                if(handle>=0) moving.Points[handle]=new[]{p.X,p.Y};
                else {
                    float dx=Math.Max(-original.Points.Min(a=>a[0]),Math.Min(Photo.Width-1-original.Points.Max(a=>a[0]),p.X-anchor.X));
                    float dy=Math.Max(-original.Points.Min(a=>a[1]),Math.Min(Photo.Height-1-original.Points.Max(a=>a[1]),p.Y-anchor.Y));
                    for(int i=0;i<moving.Points.Count;i++) moving.Points[i]=new[]{original.Points[i][0]+dx,original.Points[i][1]+dy};
                }
            } else if(drawing.Kind=="Pen") {
                var last=drawing.Points.Last();
                if((Math.Abs(p.X-last[0])+Math.Abs(p.Y-last[1]))*ImageScale>=1) drawing.Points.Add(new[]{p.X,p.Y});
            } else drawing.Points[1]=new[]{p.X,p.Y};
            Invalidate();
        }
        protected override void OnMouseUp(MouseEventArgs e) {
            base.OnMouseUp(e);
            if(drawing!=null) {
                OnMouseMove(e);var m=drawing;drawing=null;
                if(m.Kind=="Pen" || Math.Abs(m.Points[1][0]-anchor.X)+Math.Abs(m.Points[1][1]-anchor.Y)>1/ImageScale) {
                    if(m.Kind=="Highlight") {
                        Capture=false;Selected=null;drawing=m;Refresh();drawing=null;
                        m.Text=Ask("Change #"+m.Number+" · Highlight","");
                    }
                    if(m.Text!=null) Commit(m);
                }
            }
            if(moving!=null) {
                OnMouseMove(e);bool changed=moving.Points.Where((p,i)=>p[0]!=original.Points[i][0]||p[1]!=original.Points[i][1]).Any();
                moving=null;if(changed){ Remember(beforeMove); Notify(); }
            }
            panning=false;Capture=false;Invalidate();
        }
        public void CancelGesture() {
            if(moving!=null) moving.Points=original.Points;
            drawing=null;moving=null;panning=false;Capture=false;Invalidate();
        }
        protected override void OnMouseLeave(EventArgs e) { base.OnMouseLeave(e);if(!Gesturing)SetHover(null); }
        protected override void OnMouseCaptureChanged(EventArgs e) { base.OnMouseCaptureChanged(e); if(!Capture && Gesturing) CancelGesture(); }
    }
}
