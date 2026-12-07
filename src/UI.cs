using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace Draftmark {
    internal static class UI {
        public static readonly Color Navy=Color.FromArgb(28,45,51),Accent=Color.FromArgb(0,107,94), Mint=Color.FromArgb(215,240,231),
            Field=Color.FromArgb(233,238,237), Paper=Color.FromArgb(249,250,248), Muted=Color.FromArgb(77,99,103),Line=Color.FromArgb(208,218,215);
        public static readonly Font Normal=F(10),Small=F(9), Bold=F(10,true), Heading=F(15,true), Mono=new Font("Consolas",12,FontStyle.Regular,GraphicsUnit.Pixel);
        public static Font F(float size,bool bold=false) { return new Font("Segoe UI",size*96f/72f,bold?FontStyle.Bold:FontStyle.Regular,GraphicsUnit.Pixel); }
        public static readonly string[] InkColors={"#B44532","#176C9D","#26745B","#804FA0","#946115"};
        public static readonly string[] InkNames={"Brick","Blue","Green","Violet","Ochre"};
        public static Color Tint(Color ink,int percent) {
            return Color.FromArgb(255-(255-ink.R)*percent/100,255-(255-ink.G)*percent/100,255-(255-ink.B)*percent/100);
        }
        public static void Badge(Graphics g,RectangleF rect,Mark mark) {
            Color ink=ColorTranslator.FromHtml(mark.Color);
            g.SmoothingMode=SmoothingMode.AntiAlias;
            using(var fill=new SolidBrush(ink)) g.FillEllipse(fill,rect);
            using(var rim=new Pen(Color.White,Math.Max(.1f,rect.Height*.065f))) g.DrawEllipse(rim,rect);
            string number=mark.Number.ToString();
            var fg=(ink.R*.299+ink.G*.587+ink.B*.114)>160?Brushes.Black:Brushes.White;
            using(var font=new Font("Segoe UI",Math.Max(.1f,rect.Height*(number.Length<3?.54f:.43f)),FontStyle.Bold,GraphicsUnit.Pixel))
            using(var sf=new StringFormat { Alignment=StringAlignment.Center,LineAlignment=StringAlignment.Center,FormatFlags=StringFormatFlags.NoWrap })
                g.DrawString(number,font,fg,rect,sf);
        }
        public static Label Label(string text,Font font,Color color) {
            return new Label { Text=text,Font=font,ForeColor=color,AutoEllipsis=true,TextAlign=ContentAlignment.MiddleLeft,BackColor=Color.Transparent };
        }
        public static Button Button(string text,Action action,Color bg,Color fg,int width) {
            var b=new Button { Text=text,AutoSize=false,Width=width,Height=34,Font=Bold,BackColor=bg,ForeColor=fg,
                FlatStyle=FlatStyle.Flat,Cursor=Cursors.Hand,Margin=new Padding(3),UseVisualStyleBackColor=false };
            b.FlatAppearance.BorderSize=0; b.Click+=(s,e)=>action(); return b;
        }
        public static string Prompt(Form parent,string title,string initial,bool multiline) {
            using(var f=new Form {Text=title,StartPosition=FormStartPosition.CenterParent,FormBorderStyle=FormBorderStyle.FixedDialog,
                MaximizeBox=false,MinimizeBox=false,ShowInTaskbar=false,ClientSize=new Size(420,multiline?218:150),Font=Normal,BackColor=Paper}) {
                var label=Label(title,Heading,Navy);label.SetBounds(18,12,380,34);f.Controls.Add(label);
                var box=new TextBox {Text=initial,Multiline=multiline,AcceptsReturn=multiline,ScrollBars=multiline?ScrollBars.Vertical:ScrollBars.None,
                    Font=Normal,BorderStyle=BorderStyle.FixedSingle};box.SetBounds(20,56,380,multiline?100:32);f.Controls.Add(box);
                var ok=Button("Apply",()=>{f.DialogResult=DialogResult.OK;},Accent,Color.White,82);
                ok.Location=new Point(318,f.ClientSize.Height-49);f.Controls.Add(ok);
                var cancel=Button("Cancel",()=>{f.DialogResult=DialogResult.Cancel;},Field,Navy,78);cancel.Location=new Point(232,ok.Top);f.Controls.Add(cancel);
                f.CancelButton=cancel;if(!multiline) f.AcceptButton=ok;
                box.KeyDown+=(s,e)=>{ if(e.Control&&e.KeyCode==Keys.Enter) {e.SuppressKeyPress=true;f.DialogResult=DialogResult.OK;} };
                f.Shown+=(s,e)=>{box.Focus();box.SelectAll();};
                return f.ShowDialog(parent)==DialogResult.OK ? box.Text.Trim() : null;
            }
        }
        public static Bitmap Glyph(string kind,Color color) {
            var bmp=new Bitmap(22,22);
            using(var g=Graphics.FromImage(bmp)) using(var p=new Pen(color,1.7f)) using(var b=new SolidBrush(color)) {
                g.SmoothingMode=SmoothingMode.AntiAlias; p.LineJoin=LineJoin.Round;p.StartCap=p.EndCap=LineCap.Round;
                switch(kind) {
                    case "Select": g.DrawPolygon(p,new[]{new Point(5,3),new Point(17,12),new Point(11,13),new Point(8,19)});break;
                    case "Pin": g.DrawEllipse(p,3,3,16,16); using(var f=new Font("Segoe UI",10,FontStyle.Bold,GraphicsUnit.Pixel)) g.DrawString("1",f,b,7.1f,4.2f);break;
                    case "Arrow":g.DrawLine(p,4,17,17,4);g.DrawLines(p,new[]{new Point(10,4),new Point(17,4),new Point(17,11)});break;
                    case "Pen":g.DrawLines(p,new[]{new Point(3,18),new Point(5,12),new Point(15,3),new Point(18,6),new Point(8,16),new Point(3,18)});break;
                    case "Box":g.DrawRectangle(p,3,5,16,12);break;
                    case "Highlight":using(var wash=new SolidBrush(Color.FromArgb(65,color)))g.FillRectangle(wash,3,5,16,12);g.DrawRectangle(p,3,5,16,12);break;
                    case "Ellipse":g.DrawEllipse(p,2,4,18,14);break;
                    case "Text":g.DrawLines(p,new[]{new Point(4,7),new Point(4,4),new Point(18,4),new Point(18,7)});g.DrawLine(p,11,4,11,18);g.DrawLine(p,7,18,15,18);break;
                    case "Pan":g.DrawLine(p,3,11,19,11);g.DrawLine(p,11,3,11,19);g.DrawLines(p,new[]{new Point(8,6),new Point(11,3),new Point(14,6)});g.DrawLines(p,new[]{new Point(8,16),new Point(11,19),new Point(14,16)});g.DrawLines(p,new[]{new Point(6,8),new Point(3,11),new Point(6,14)});g.DrawLines(p,new[]{new Point(16,8),new Point(19,11),new Point(16,14)});break;
                }
            }
            return bmp;
        }
    }
    internal class Brand : Control {
        public Brand() { Width=164;Height=46; }
        protected override void OnPaint(PaintEventArgs e) {
            var g=e.Graphics;var form=FindForm();
            // The program's own icon, which studio/logo.py draws.
            if(form!=null&&form.Icon!=null) using(var icon=new Icon(form.Icon,32,32)) g.DrawIcon(icon,new Rectangle(2,(Height-32)/2,32,32));
            using(var font=UI.F(18,true)) TextRenderer.DrawText(g,"MarkIt",font,new Rectangle(40,0,122,Height),Color.White,TextFormatFlags.Left|TextFormatFlags.VerticalCenter);
        }
    }
    internal class ViewTile : Button {
        public Bitmap Thumb;
        public Sheet Sheet; public int Index; public bool Active;
        public ViewTile() { FlatStyle=FlatStyle.Flat;FlatAppearance.BorderSize=0;Cursor=Cursors.Hand;DoubleBuffered=true; }
        protected override void Dispose(bool disposing) { if(disposing && Thumb!=null) Thumb.Dispose();base.Dispose(disposing); }
        protected override void OnPaint(PaintEventArgs e) {
            var g=e.Graphics;g.Clear(Active?UI.Mint:Color.White);
            g.InterpolationMode=InterpolationMode.HighQualityBicubic;
            var r=new Rectangle(7,7,62,Height-14);
            using(var bg=new SolidBrush(UI.Paper)) g.FillRectangle(bg,r);
            if(Thumb!=null) {
                float s=Math.Min(r.Width/(float)Thumb.Width,r.Height/(float)Thumb.Height);
                int w=(int)(Thumb.Width*s),h=(int)(Thumb.Height*s);g.DrawImage(Thumb,r.X+(r.Width-w)/2,r.Y+(r.Height-h)/2,w,h);
            }
            using(var pen=new Pen(Active?UI.Accent:UI.Line,Active?2:1)) g.DrawRectangle(pen,1,1,Width-3,Height-3);
            int labelY=Sheet.Marks.Count>0?Height/2-19:Height/2-12;
            TextRenderer.DrawText(g,Sheet.Name,UI.Bold,new Rectangle(74,labelY,Width-77,24),UI.Navy,TextFormatFlags.Left|TextFormatFlags.VerticalCenter|TextFormatFlags.EndEllipsis);
            if(Sheet.Marks.Count>0) TextRenderer.DrawText(g,Sheet.Marks.Count+(Sheet.Marks.Count==1?" change":" changes"),UI.Small,new Rectangle(74,labelY+22,Width-77,18),UI.Muted,TextFormatFlags.Left|TextFormatFlags.VerticalCenter);
            if(Focused && ShowFocusCues) ControlPaint.DrawFocusRectangle(g,new Rectangle(4,4,Width-8,Height-8));
        }
    }
}
