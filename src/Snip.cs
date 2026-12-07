using System;
using System.Drawing;
using System.Windows.Forms;

namespace Draftmark {
    internal sealed class SnipOverlay : Form {
        readonly Bitmap desktop;
        Point anchor,tip;
        bool dragging;
        public Bitmap Result;
        SnipOverlay(Bitmap shot,Rectangle screen) {
            desktop=shot;StartPosition=FormStartPosition.Manual;FormBorderStyle=FormBorderStyle.None;Bounds=screen;
            ShowInTaskbar=false;TopMost=true;DoubleBuffered=true;KeyPreview=true;Cursor=Cursors.Cross;
            AutoScaleMode=AutoScaleMode.None;
            KeyDown+=(s,e)=>{ if(e.KeyCode==Keys.Escape) Close(); };
        }
        public static Bitmap Take() {
            var screen=SystemInformation.VirtualScreen;
            using(var shot=new Bitmap(screen.Width,screen.Height)) {
                using(var g=Graphics.FromImage(shot)) g.CopyFromScreen(screen.Left,screen.Top,0,0,shot.Size,CopyPixelOperation.SourceCopy);
                using(var overlay=new SnipOverlay(shot,screen)) { overlay.ShowDialog();return overlay.Result; }
            }
        }
        Rectangle RegionBox { get { return Rectangle.Intersect(ClientRectangle,Rectangle.FromLTRB(Math.Min(anchor.X,tip.X),Math.Min(anchor.Y,tip.Y),Math.Max(anchor.X,tip.X),Math.Max(anchor.Y,tip.Y))); } }
        protected override void OnPaint(PaintEventArgs e) {
            var g=e.Graphics;g.DrawImageUnscaled(desktop,0,0);
            using(var dim=new SolidBrush(Color.FromArgb(92,12,24,30))) g.FillRectangle(dim,ClientRectangle);
            var box=RegionBox;
            if(dragging&&box.Width>0&&box.Height>0) {
                g.DrawImage(desktop,box,box,GraphicsUnit.Pixel);
                using(var pen=new Pen(Color.MediumSpringGreen,2)) g.DrawRectangle(pen,box);
            } else {
                var area=Screen.FromPoint(Cursor.Position).Bounds;
                var start=PointToClient(new Point(area.Left+(area.Width-360)/2,area.Top+24));
                var rect=new Rectangle(start.X,start.Y,360,42);
                using(var b=new SolidBrush(UI.Navy)) g.FillRectangle(b,rect);
                TextRenderer.DrawText(g,"Drag to capture a view   ·   Esc to cancel",UI.Bold,rect,Color.White,TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter);
            }
        }
        protected override void OnMouseDown(MouseEventArgs e) {
            if(e.Button==MouseButtons.Right) { Close();return; }
            if(e.Button!=MouseButtons.Left) return;anchor=tip=e.Location;dragging=true;Capture=true;Invalidate();
        }
        protected override void OnMouseMove(MouseEventArgs e) { tip=e.Location;Invalidate(); }
        protected override void OnMouseUp(MouseEventArgs e) {
            if(!dragging||e.Button!=MouseButtons.Left) return;
            tip=e.Location;var box=RegionBox;dragging=false;Capture=false;
            if(box.Width<3||box.Height<3) {Invalidate();return;}
            Result=desktop.Clone(box,desktop.PixelFormat);DialogResult=DialogResult.OK;
        }
    }
}
