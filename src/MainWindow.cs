using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;

namespace Draftmark {
    internal sealed class MainWindow : Form {
        readonly Editor editor=new Editor();
        readonly ToolTip hints=new ToolTip();
        readonly FlowLayoutPanel tiles=new FlowLayoutPanel(), tools=new FlowLayoutPanel();
        readonly Dictionary<string,Button> toolButtons=new Dictionary<string,Button>();
        readonly Label empty=UI.Label("Choose Pin or Highlight, then mark the drawing. Your changes will appear here.",UI.Normal,UI.Muted);
        readonly Label title=UI.Label("CAD review",UI.Heading,Color.White), angle=UI.Label("Review canvas",UI.Heading,UI.Navy),
            viewCount=UI.Label("",UI.Mono,UI.Muted), count=UI.Label("",UI.Mono,UI.Muted), zoom=UI.Label("",UI.Mono,UI.Muted),
            status=UI.Label("",UI.Small,UI.Muted), guide=UI.Label("",UI.Small,UI.Muted), source=UI.Label("",UI.Small,UI.Muted);
        readonly TextBox brief=new TextBox();
        readonly ListBox marks=new ListBox();
        readonly Timer poll=new Timer { Interval=1600 },autosave=new Timer {Interval=450};
        readonly HashSet<string> known=new HashSet<string>();
        Button incoming,edit,remove,library,addViews,importButton,more,inkButton;
        Review active;
        string pending;
        bool loading,dirty,busy;
        static readonly string[] Tools={"Select","Pin","Highlight","Arrow","Text","Pen","Box","Ellipse","Pan"};
        static readonly string[] KeysFor={"V","N","G","A","T","P","R","O","H"};
        public MainWindow() {
            Text="MarkIt — CAD review";Icon=System.Drawing.Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            Font=UI.Normal;BackColor=UI.Paper;AutoScaleMode=AutoScaleMode.None;StartPosition=FormStartPosition.CenterScreen;
            var work=Screen.PrimaryScreen.WorkingArea;
            MinimumSize=new Size(Math.Min(980,work.Width),Math.Min(570,work.Height));Size=new Size(Math.Min(1370,work.Width-12),Math.Min(874,work.Height-20));KeyPreview=true;
            Build();
            editor.Ask=(caption,value)=>UI.Prompt(this,caption,value,true);
            editor.Changed=()=>{dirty=true;Flush();RefreshMarks();};
            editor.Selection=SyncSelection;
            editor.HoverChanged=()=>marks.Invalidate();
            editor.SelectTool=()=>SetTool("Select");
            editor.ZoomChanged=()=>zoom.Text=Math.Round(editor.Zoom*100)+"%";
            brief.TextChanged+=(s,e)=>{if(!loading&&active!=null) {active.Instructions=brief.Text;dirty=true;autosave.Stop();autosave.Start();}};
            autosave.Tick+=(s,e)=>{autosave.Stop();Safe(Flush);};
            poll.Tick+=(s,e)=>Safe(CheckDelivery);
            Shown+=(s,e)=>Safe(StartLibrary);
            FormClosing+=(s,e)=>{ try {editor.CancelGesture();Flush();} catch(Exception ex) {e.Cancel=true;Error(ex);} };
            FormClosed+=(s,e)=>{poll.Dispose();autosave.Dispose();hints.Dispose();};
            AllowDrop=true;
            DragEnter+=(s,e)=>{if(!busy&&e.Data.GetDataPresent(DataFormats.FileDrop)) e.Effect=DragDropEffects.Copy;};
            DragDrop+=(s,e)=>{ if(!busy) Import((string[])e.Data.GetData(DataFormats.FileDrop)); };
            SetTool("Pin");
        }
        void Safe(Action action) { try { action(); } catch(Exception e) { Error(e); } }
        void Error(Exception e) { MessageBox.Show(this,e.Message,"MarkIt",MessageBoxButtons.OK,MessageBoxIcon.Information); }
        static TableLayoutPanel Grid(int columns,int rows,Color color) { return new TableLayoutPanel {ColumnCount=columns,RowCount=rows,Dock=DockStyle.Fill,BackColor=color,Margin=Padding.Empty,Padding=Padding.Empty}; }
        static void Put(TableLayoutPanel grid,Control c,int x,int y) { c.Margin=Padding.Empty;c.Dock=DockStyle.Fill;grid.Controls.Add(c,x,y); }
        static void Row(TableLayoutPanel t,float h) {t.RowStyles.Add(new RowStyle(h<0?SizeType.Percent:SizeType.Absolute,h<0?100:h));}
        static void Col(TableLayoutPanel t,float w) {t.ColumnStyles.Add(new ColumnStyle(w<0?SizeType.Percent:SizeType.Absolute,w<0?100:w));}
        static void Flow(FlowLayoutPanel p,Color color) { p.BackColor=color;p.WrapContents=false;p.Margin=Padding.Empty;p.Padding=Padding.Empty; }
        static Label Pad(Label label,int left) {label.Padding=new Padding(left,0,4,0);return label;}
        Button B(string name,Action action,Color bg,Color fg,int w) {return UI.Button(name,()=>Safe(action),bg,fg,w);}
        void Build() {
            var root=Grid(1,3,UI.Paper);Col(root,-1);Row(root,62);Row(root,-1);Row(root,28);Controls.Add(root);
            var header=Grid(3,1,UI.Navy);Col(header,173);Col(header,-1);Col(header,440);Row(header,-1);Put(root,header,0,0);
            var brand=new Brand();Put(header,brand,0,0);brand.Margin=new Padding(14,0,0,0);
            Put(header,title,1,0);title.Font=UI.F(12,true);title.Padding=new Padding(12,0,2,0);
            var actions=new FlowLayoutPanel();Flow(actions,UI.Navy);actions.Padding=new Padding(0,11,0,0);Put(header,actions,2,0);
            var dark=Color.FromArgb(48,67,72);
            library=B("Library ▾",LibraryMenu,dark,Color.White,88);actions.Controls.Add(library);
            importButton=B("Import ▾",ImportMenu,dark,Color.White,87);actions.Controls.Add(importButton);
            var snip=B("Snip",()=>Snip(),dark,Color.White,67);hints.SetToolTip(snip,"Capture a region of the desktop  (Ctrl+Shift+S)");actions.Controls.Add(snip);
            var export=B("Export review  ↗",()=>Export(),Color.FromArgb(157,229,202),UI.Navy,139);actions.Controls.Add(export);
            var body=Grid(3,1,UI.Line);Col(body,190);Col(body,-1);Col(body,284);Row(body,-1);Put(root,body,0,1);
            var left=Grid(1,3,Color.White);Col(left,-1);Row(left,57);Row(left,-1);Row(left,51);Put(body,left,0,0);left.Margin=new Padding(0,0,1,0);
            var leftHeader=Grid(2,1,Color.White);Col(leftHeader,-1);Col(leftHeader,48);Row(leftHeader,-1);Put(left,leftHeader,0,0);
            Put(leftHeader,Pad(UI.Label("Model views",UI.Bold,UI.Navy),13),0,0);Put(leftHeader,viewCount,1,0);
            Flow(tiles,Color.White);tiles.FlowDirection=FlowDirection.TopDown;tiles.AutoScroll=true;tiles.Padding=new Padding(9,0,4,4);Put(left,tiles,0,1);
            addViews=B("+  Add views",AddMenu,UI.Field,UI.Navy,160);Put(left,addViews,0,2);addViews.Margin=new Padding(10,7,10,9);
            var center=Grid(1,4,Color.White);Col(center,-1);Row(center,59);Row(center,62);Row(center,-1);Row(center,43);Put(body,center,1,0);
            var viewBar=Grid(2,1,Color.White);Col(viewBar,-1);Col(viewBar,153);Row(viewBar,-1);Put(center,viewBar,0,0);Put(viewBar,Pad(angle,17),0,0);
            var z=new FlowLayoutPanel();Flow(z,Color.White);z.Padding=new Padding(0,12,0,0);Put(viewBar,z,1,0);
            z.Controls.Add(B("−",()=>Zoom(.8f),UI.Paper,UI.Navy,26));zoom.Size=new Size(42,33);zoom.TextAlign=ContentAlignment.MiddleCenter;z.Controls.Add(zoom);
            z.Controls.Add(B("+",()=>Zoom(1.25f),UI.Paper,UI.Navy,26));z.Controls.Add(B("Fit",editor.Fit,UI.Paper,UI.Navy,33));
            Flow(tools,UI.Paper);tools.Padding=new Padding(12,2,0,0);Put(center,tools,0,1);
            for(int i=0;i<5;i++) {
                string name=Tools[i];var b=B(name,()=>SetTool(name),UI.Paper,UI.Navy,name=="Highlight"?70:55);
                b.Height=49;b.Font=UI.Small;b.TextImageRelation=TextImageRelation.ImageAboveText;
                b.AccessibleName=name;b.Image=UI.Glyph(name,UI.Navy);b.Margin=new Padding(2,3,1,3);
                hints.SetToolTip(b,name+"  ("+KeysFor[i]+")");toolButtons.Add(name,b);tools.Controls.Add(b);
            }
            more=B("More ▾",MoreTools,UI.Paper,UI.Navy,71);more.Height=49;more.Font=UI.Small;tools.Controls.Add(more);
            var undo=B("↶",()=>editor.Undo(false),UI.Paper,UI.Navy,25);undo.Margin=new Padding(5,10,0,3);hints.SetToolTip(undo,"Undo  (Ctrl+Z)");tools.Controls.Add(undo);
            var redo=B("↷",()=>editor.Undo(true),UI.Paper,UI.Navy,25);redo.Margin=new Padding(0,10,0,3);hints.SetToolTip(redo,"Redo  (Ctrl+Y)");tools.Controls.Add(redo);
            Put(center,editor,0,2);
            var options=new FlowLayoutPanel();Flow(options,Color.White);options.Padding=new Padding(11,5,0,0);Put(center,options,0,3);
            inkButton=B("",ColorMenu,Color.White,UI.Muted,198);inkButton.Font=UI.Small;inkButton.Height=28;inkButton.TextAlign=ContentAlignment.MiddleLeft;options.Controls.Add(inkButton);
            guide.AutoSize=true;guide.MinimumSize=new Size(0,28);options.Controls.Add(guide);
            var right=Grid(1,8,Color.White);Col(right,-1);foreach(var h in new[]{58,-1,44,1,46,91,9,42}) Row(right,h);Put(body,right,2,0);right.Margin=new Padding(1,0,0,0);
            var mh=Grid(2,1,Color.White);Col(mh,-1);Col(mh,45);Row(mh,-1);Put(right,mh,0,0);
            Put(mh,Pad(UI.Label("Changes on this view",UI.F(13,true),UI.Navy),15),0,0);Put(mh,count,1,0);
            Put(right,Pad(UI.Label("Whole-review note",UI.Bold,UI.Muted),15),0,4);
            brief.Multiline=true;brief.ScrollBars=ScrollBars.Vertical;brief.AcceptsReturn=true;brief.BorderStyle=BorderStyle.FixedSingle;brief.Font=UI.Normal;brief.BackColor=UI.Paper;brief.AccessibleName="Overall change request";
            Put(right,brief,0,5);brief.Margin=new Padding(15,0,14,0);
            marks.DrawMode=DrawMode.OwnerDrawFixed;marks.ItemHeight=79;marks.IntegralHeight=false;marks.BorderStyle=BorderStyle.None;marks.AccessibleName="Changes on this view";
            marks.DrawItem+=DrawMark;marks.SelectedIndexChanged+=(s,e)=>{if(!loading && marks.SelectedItem!=null) {SetTool("Select");editor.Reveal((Mark)marks.SelectedItem);}};marks.DoubleClick+=(s,e)=>Safe(()=>editor.EditMark(marks.SelectedItem as Mark));
            marks.MouseMove+=(s,e)=>{int i=marks.IndexFromPoint(e.Location);editor.SetHover(i<0?null:(Mark)marks.Items[i]);};
            marks.MouseLeave+=(s,e)=>editor.SetHover(null);
            var listArea=new Panel{BackColor=Color.White};Put(right,listArea,0,1);listArea.Padding=new Padding(11,0,11,0);
            listArea.Controls.Add(marks);marks.Dock=DockStyle.Fill;
            empty.Height=64;empty.Dock=DockStyle.Top;empty.Padding=new Padding(5);listArea.Controls.Add(empty);
            var row=new FlowLayoutPanel();Flow(row,Color.White);row.Padding=new Padding(11,0,0,0);Put(right,row,0,2);
            edit=B("Edit note",()=>editor.EditMark(editor.Selected),UI.Field,UI.Navy,96);remove=B("Delete mark",editor.DeleteSelected,UI.Field,UI.Navy,105);
            row.Controls.Add(edit);row.Controls.Add(remove);
            Put(right,new Panel{BackColor=UI.Line},0,3);Put(right,Pad(source,15),0,7);
            var foot=Grid(2,1,UI.Field);Col(foot,182);Col(foot,-1);Row(foot,-1);Put(root,foot,0,2);
            incoming=B("●   Listening for CAD",OpenPending,UI.Field,UI.Accent,180);incoming.Font=UI.Small;Put(foot,incoming,0,0);
            status.TextAlign=ContentAlignment.MiddleRight;status.Padding=new Padding(0,0,12,0);Put(foot,status,1,0);
        }
        void ColorMenu() {
            ShowMenu(inkButton,m=>{
                if(editor.Selected==null) Item(m,"Automatic · cycle through colors",()=>{editor.SetColor(null);SyncSelection();});
                for(int i=0;i<UI.InkColors.Length;i++) {string c=UI.InkColors[i];Item(m,UI.InkNames[i],()=>{editor.SetColor(c);SyncSelection();});}
            });
        }
        void MoreTools() {
            ShowMenu(more,m=>{
                for(int i=5;i<Tools.Length;i++) {string name=Tools[i];Item(m,name+"    "+KeysFor[i],()=>SetTool(name));}
                m.Items.Add(new ToolStripSeparator());
                foreach(string weight in new[]{"Fine","Standard","Bold"}) {
                    string name=weight;var item=new ToolStripMenuItem(name+" stroke");
                    float value=name=="Fine"?.65f:name=="Bold"?1.6f:1f;item.Checked=editor.Weight==value;item.Click+=(s,e)=>editor.Weight=value;m.Items.Add(item);
                }
            });
        }
        void SetTool(string name) {
            editor.CancelGesture();editor.Tool=name;
            editor.Cursor=name=="Select"?Cursors.Default:name=="Pan"?Cursors.SizeAll:Cursors.Cross;
            foreach(var pair in toolButtons) pair.Value.BackColor=pair.Key==name?UI.Field:UI.Paper;
            more.Text=toolButtons.ContainsKey(name)?"More ▾":name+" ▾";more.BackColor=toolButtons.ContainsKey(name)?UI.Paper:UI.Field;
            if(name!="Select") editor.SelectMark(null);
            var tips=new[]{"Click a mark to select it.","Click a feature to add a note.","Drag over the area to change.","Drag toward the feature.","Click to place text.","Drag to sketch.","Drag to outline an area.","Drag to circle a feature.","Drag to pan."};
            guide.Text=tips[Array.IndexOf(Tools,name)];
        }
        void Zoom(float factor) {editor.ZoomBy(factor,new Point(editor.Width/2,editor.Height/2));}
        void ShowMenu(Control anchor,Action<ContextMenuStrip> fill) {
            var m=new ContextMenuStrip {Font=UI.Normal};fill(m);m.Closed+=(s,e)=>BeginInvoke(new Action(m.Dispose));m.Show(anchor,new Point(0,anchor.Height));
        }
        void Item(ContextMenuStrip menu,string text,Action action) {menu.Items.Add(text,null,(s,e)=>Safe(action));}
        void LibraryMenu() {
            ShowMenu(library,m=>{
                if(active!=null) {Item(m,"Rename this review…",()=>{string n=UI.Prompt(this,"Review name",active.Title,false);if(!String.IsNullOrWhiteSpace(n)){active.Title=n;dirty=true;Flush();title.Text=n;}});m.Items.Add(new ToolStripSeparator());}
                foreach(var id in Library.Ids()) {
                    var r=Library.Load(id);DateTime when=DateTime.Parse(r.Created).ToLocalTime();
                    var item=new ToolStripMenuItem(r.Title+"   ·   "+when.ToString("d MMM HH:mm")){Checked=active!=null&&r.Id==active.Id};
                    item.Click+=(s,e)=>Safe(()=>OpenReview(r.Id));m.Items.Add(item);
                }
                if(m.Items.Count==0) Item(m,"Import a first review…",ChooseFiles);
            });
        }
        void ImportMenu() {
            ShowMenu(importButton,m=>{
                Item(m,"STL model or image set…",ChooseFiles);
                Item(m,"Onshape Part Studio or Assembly…",()=>{var url=UI.Prompt(this,"Onshape tab URL","",false);if(!String.IsNullOrWhiteSpace(url)) Import(new[]{url});});
                Item(m,"Start from a screen snip…",()=>Snip(true));
            });
        }
        void AddMenu() {
            ShowMenu(addViews,m=>{
                Item(m,"Snip screen region…",()=>Snip());
                Item(m,"Add images…",ChooseImages);
                Item(m,"Paste image from clipboard",Paste);
                if(editor.Sheet!=null) {m.Items.Add(new ToolStripSeparator());Item(m,"Rename current view…",RenameView);}
            });
        }
        void ChooseFiles() {
            using(var box=new OpenFileDialog {Title="Start a CAD review",Filter="CAD and images|*.stl;*.png;*.jpg;*.jpeg;*.bmp;*.tif;*.tiff|All files|*.*",Multiselect=true})
                if(box.ShowDialog(this)==DialogResult.OK) Import(box.FileNames);
        }
        async void Import(string[] files) {
            if(busy || files==null || files.Length==0) return;
            busy=true;Enabled=false;UseWaitCursor=true;status.Text="Preparing CAD views…";Update();
            try {Flush();var r=await Task.Run(()=>Library.Import(files,null,null));known.Add(r.Id);OpenReview(r.Id);}
            catch(Exception ex) { Error(ex);status.Text="Import stopped"; }
            finally {busy=false;Enabled=true;UseWaitCursor=false;}
        }
        void ChooseImages() {
            using(var box=new OpenFileDialog {Title="Add views to this review",Filter="Images|*.png;*.jpg;*.jpeg;*.bmp;*.tif;*.tiff",Multiselect=true}) {
                if(box.ShowDialog(this)!=DialogResult.OK) return;
                if(active==null) {Import(box.FileNames);return;}
                var added=new List<Sheet>();
                foreach(string path in box.FileNames) using(var img=Library.ReadImage(path))
                    added.Add(Library.WriteImage(Library.Folder(active),Path.GetFileNameWithoutExtension(path),img,path));
                active.Views.AddRange(added);dirty=true;Flush();BuildTiles();ShowView(added[0]);
            }
        }
        void RenameView() {
            var v=editor.Sheet;string n=UI.Prompt(this,"View name",v.Name,false);
            if(String.IsNullOrWhiteSpace(n)) return;
            v.Name=n;dirty=true;Flush();angle.Text=n;foreach(Control c in tiles.Controls) c.Invalidate();
        }
        async void Snip(bool newReview=false) {
            if(busy) return;busy=true;
            try {
                Hide();await Task.Delay(280);
                using(var image=SnipOverlay.Take()) { Show();Activate();if(image!=null) AddBitmap(image,"Screen snip",newReview); }
            } catch(Exception ex) {Show();Error(ex);} finally {busy=false;Show();Activate();}
        }
        void Paste() {
            if(Clipboard.ContainsImage()) {using(var img=Clipboard.GetImage()) using(var bitmap=new Bitmap(img)) AddBitmap(bitmap,"Clipboard",false);}
            else if(Clipboard.ContainsFileDropList()) {var files=Clipboard.GetFileDropList().Cast<string>().ToArray();Import(files);}
            else MessageBox.Show(this,"Copy an image or use Snip to capture a screen region.","Paste image");
        }
        void AddBitmap(Bitmap image,string provenance,bool fresh) {
            string name=UI.Prompt(this,"Name this view","Detail "+((fresh||active==null)?1:active.Views.Count+1).ToString("00"),false);
            if(String.IsNullOrWhiteSpace(name)) return;
            if(fresh||active==null) {
                var r=Library.Create(name,provenance,(dir,review)=>review.Views.Add(Library.WriteImage(dir,name,image,provenance)));
                known.Add(r.Id);OpenReview(r.Id);return;
            }
            var view=Library.WriteImage(Library.Folder(active),name,image,provenance);active.Views.Add(view);dirty=true;Flush();BuildTiles();ShowView(view);
        }
        void StartLibrary() {
            var ids=Library.Ids().ToList();known.UnionWith(ids);
            if(ids.Count>0) {
                string pick=ids[0],file=Path.Combine(Library.Home,"last-review.txt");
                if(File.Exists(file)) {var lines=File.ReadAllLines(file);if(lines.Length==2&&lines[1]==ids[0]&&known.Contains(lines[0])) pick=lines[0];}
                OpenReview(pick);
            } else {brief.Enabled=false;RefreshMarks();status.Text="Ready";viewCount.Text="00";}
            poll.Start();
        }
        void CheckDelivery() {
            if(busy||editor.Gesturing||(!Visible)||OwnedForms.Length>0||Application.OpenForms.Cast<Form>().Any(f=>f!=this&&f.Visible)) return;
            var added=Library.Ids().Where(id=>!known.Contains(id)).ToList();
            if(added.Count==0) return;
            known.UnionWith(added);pending=added[0];
            if(active==null || (!brief.Focused && String.IsNullOrWhiteSpace(active.Instructions) && active.Views.All(v=>v.Marks.Count==0))) OpenPending();
            else {incoming.Text="●   Open new CAD review";incoming.BackColor=UI.Mint;hints.SetToolTip(incoming,"New CAD views have arrived. Your current review is saved in Library.");}
        }
        void OpenPending() { if(pending!=null) OpenReview(pending);else LibraryMenu(); }
        void Flush() { if(!dirty||active==null) return;Library.Save(active);dirty=false;status.Text="Saved locally  ·  "+DateTime.Now.ToString("HH:mm"); }
        void OpenReview(string id) {
            Flush();var r=Library.Load(id);
            active=r;known.Add(id);editor.ClearHistory();loading=true;brief.Text=active.Instructions;brief.Enabled=true;loading=false;
            title.Text=r.Title;Text=r.Title+"  ·  MarkIt";hints.SetToolTip(title,r.Title);
            source.Text=r.Source.StartsWith("https://")?"Source   ·   Onshape revision":"Source   ·   "+Path.GetFileName(r.Source);
            hints.SetToolTip(source,r.Source);status.Text="Saved locally";
            BuildTiles();ShowView(active.Views.First());
            if(id==pending){pending=null;incoming.Text="●   Listening for CAD";incoming.BackColor=UI.Field;}
            Library.AtomicText(Path.Combine(Library.Home,"last-review.txt"),id+Environment.NewLine+Library.Ids().First());
        }
        void BuildTiles() {
            tiles.SuspendLayout();try {
                while(tiles.Controls.Count>0) tiles.Controls[0].Dispose();
                for(int i=0;i<active.Views.Count;i++) {
                    var sheet=active.Views[i];
                    using(var image=Library.ReadImage(Path.Combine(Library.Folder(active),sheet.Image))) {
                        float scale=Math.Min(300f/image.Width,180f/image.Height);
                        var thumb=new Bitmap(Math.Max(1,(int)(image.Width*scale)),Math.Max(1,(int)(image.Height*scale)));
                        using(var g=Graphics.FromImage(thumb)) {g.InterpolationMode=InterpolationMode.HighQualityBicubic;g.DrawImage(image,0,0,thumb.Width,thumb.Height);}
                        var tile=new ViewTile {Thumb=thumb,Sheet=sheet,Index=i,Width=155,Height=69,Margin=new Padding(1,0,2,7),AccessibleName=sheet.Name};
                        tile.Click+=(s,e)=>Safe(()=>ShowView(sheet));tiles.Controls.Add(tile);
                    }
                }
                viewCount.Text=active.Views.Count.ToString("00");
            } finally {tiles.ResumeLayout();}
        }
        void ShowView(Sheet v) {
            var image=Library.ReadImage(Path.Combine(Library.Folder(active),v.Image));
            editor.ShowSheet(active,v,image);angle.Text=v.Name;
            foreach(ViewTile tile in tiles.Controls) {tile.Active=tile.Sheet==v;tile.Invalidate();}
            RefreshMarks();
        }
        void RefreshMarks() {
            loading=true;marks.Items.Clear();
            if(editor.Sheet!=null) foreach(var m in editor.Sheet.Marks) marks.Items.Add(m);
            loading=false;count.Text=marks.Items.Count.ToString();empty.Visible=marks.Items.Count==0;marks.Visible=marks.Items.Count>0;
            foreach(Control tile in tiles.Controls) tile.Invalidate();
            SyncSelection();
        }
        void SyncSelection() {
            loading=true;marks.SelectedItem=editor.Selected;loading=false;
            var m=editor.Selected;
            edit.Visible=remove.Visible=m!=null;
            edit.Text=m==null?"Edit note":"Edit #"+m.Number;remove.Text=m==null?"Delete":"Delete #"+m.Number;
            string color=m==null?editor.NewColor:m.Color;
            int i=Array.IndexOf(UI.InkColors,color);
            string name=i<0?"Custom":UI.InkNames[i];
            inkButton.ForeColor=ColorTranslator.FromHtml(color);
            inkButton.Text=m==null?(editor.FixedColor==null?"●   New marks · Auto color ▾":"●   New marks · "+name+" ▾"):"●   #"+m.Number+" "+m.Kind+" · "+name+" ▾";
            hints.SetToolTip(inkButton,m==null?"Choose the color of new marks":"Change the color of #"+m.Number);
            marks.Invalidate();
        }
        void DrawMark(object sender,DrawItemEventArgs e) {
            if(e.Index<0)return;var m=(Mark)marks.Items[e.Index];var g=e.Graphics;var r=e.Bounds;
            bool sel=m==editor.Selected,hover=m==editor.Hovered;
            Color color=ColorTranslator.FromHtml(m.Color);
            using(var bg=new SolidBrush(UI.Tint(color,sel?14:hover?9:3))) g.FillRectangle(bg,r.X,r.Y+2,r.Width,r.Height-5);
            if(sel||hover)using(var bar=new SolidBrush(color)) g.FillRectangle(bar,r.X,r.Y+2,3,r.Height-5);
            UI.Badge(g,new RectangleF(r.X+9,r.Y+11,28,28),m);
            TextRenderer.DrawText(g,"Change "+m.Number+"  ·  "+m.Kind,UI.Bold,new Rectangle(r.X+45,r.Y+6,r.Width-50,23),UI.Navy,TextFormatFlags.VerticalCenter|TextFormatFlags.EndEllipsis);
            TextRenderer.DrawText(g,String.IsNullOrWhiteSpace(m.Text)?"Double-click to add a note":m.Text.Replace("\r"," ").Replace("\n"," "),UI.Normal,new Rectangle(r.X+45,r.Y+30,r.Width-52,40),UI.Muted,TextFormatFlags.WordBreak|TextFormatFlags.EndEllipsis|TextFormatFlags.NoPrefix);
        }
        async void Export() {
            if(active==null || busy) return;
            busy=true;Enabled=false;UseWaitCursor=true;status.Text="Writing review…";Update();
            try {Flush();var r=active;var p=await Task.Run(()=>Exporter.Write(r,Path.Combine(Library.Files,"Exports")));Enabled=true;UseWaitCursor=false;status.Text="Review exported";Exporter.ShowResult(this,p);}
            catch(Exception e) {Error(e);status.Text="Export stopped";} finally {Enabled=true;busy=false;UseWaitCursor=false;}
        }
        protected override bool ProcessCmdKey(ref Message msg,Keys keyData) {
            if(busy) return base.ProcessCmdKey(ref msg,keyData);
            if(keyData==(Keys.Control|Keys.Shift|Keys.S)){Snip();return true;}
            if(keyData==(Keys.Control|Keys.E)){Export();return true;}
            if(brief.Focused) return base.ProcessCmdKey(ref msg,keyData);
            if(keyData==(Keys.Control|Keys.V)){Safe(Paste);return true;}
            if(keyData==(Keys.Control|Keys.Z)){Safe(()=>editor.Undo(false));return true;}
            if(keyData==(Keys.Control|Keys.Y)||keyData==(Keys.Control|Keys.Shift|Keys.Z)){Safe(()=>editor.Undo(true));return true;}
            if(keyData==Keys.Delete){Safe(editor.DeleteSelected);return true;}
            if(keyData==Keys.Escape){editor.CancelGesture();SetTool("Select");return true;}
            if(keyData==Keys.F){editor.Fit();return true;}
            int i=Array.IndexOf(KeysFor,keyData.ToString());if(i>=0){SetTool(Tools[i]);return true;}
            return base.ProcessCmdKey(ref msg,keyData);
        }
    }
}
