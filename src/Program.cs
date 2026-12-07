using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;
using System.Reflection;

[assembly: AssemblyTitle("MarkIt")]
[assembly: AssemblyDescription("Multi-view CAD markup and review")]
[assembly: AssemblyVersion("1.1.0.0")]
namespace Draftmark {
    internal static class Program {
        [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr window);
        [DllImport("user32.dll")] static extern bool IsIconic(IntPtr window);
        [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr window,int how);
        [STAThread]
        static int Main(string[] args) {
            ServicePointManager.SecurityProtocol=SecurityProtocolType.Tls12;
            if(args.Length>0) {
                try {
                    if(args.Length==2 && args[0]=="--export") {
                        var review=Library.Load(args[1]);var packet=Exporter.Write(review,Path.Combine(Library.Files,"Exports"));
                        Console.WriteLine(packet.DirectoryPath);return 0;
                    }
                    if(args[0]!="--publish") throw new ArgumentException("Usage: Draftmark.exe --publish [--title NAME] [--source REFERENCE] model.stl | ONSHAPE_TAB_URL | images...");
                    var files=new List<string>();string title=null,source=null;
                    for(int i=1;i<args.Length;i++) {
                        string arg=args[i];
                        if(arg=="--title"||arg=="--source") {
                            if(++i>=args.Length) throw new ArgumentException("Missing value for "+arg);
                            if(arg=="--title") title=args[i];else source=args[i];
                        } else files.Add(arg);
                    }
                    var r=Library.Import(files.ToArray(),title,source);Console.WriteLine(Library.Folder(r));return 0;
                } catch(Exception e) { Console.Error.WriteLine("MarkIt: "+e.Message);return 1; }
            }
            Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
            bool first;
            using(var mutex=new Mutex(true,@"Local\Draftmark-"+Library.Home.ToUpperInvariant().GetHashCode().ToString("X8"),out first)) {
                if(!first) {
                    foreach(var p in Process.GetProcessesByName(Process.GetCurrentProcess().ProcessName)) using(p) {
                        if(p.Id==Process.GetCurrentProcess().Id||p.MainWindowHandle==IntPtr.Zero) continue;
                        if(IsIconic(p.MainWindowHandle)) ShowWindow(p.MainWindowHandle,9);
                        SetForegroundWindow(p.MainWindowHandle);break;
                    }
                    return 0;
                }
                Application.ThreadException+=(s,e)=>MessageBox.Show(e.Exception.Message,"MarkIt",MessageBoxButtons.OK,MessageBoxIcon.Warning);
                using(var window=new MainWindow()) Application.Run(window);
            }
            return 0;
        }
    }
}
