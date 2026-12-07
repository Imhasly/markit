using System;
using System.Collections;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Net;
using System.Text;
using System.Text.RegularExpressions;
using System.Web;

namespace Draftmark {
    internal static class Onshape {
        const string Host="https://cad.onshape.com";
        static readonly Regex TabPath=new Regex(@"^/documents/([0-9a-f]{24})/([wvm])/([0-9a-f]{24})/e/([0-9a-f]{24})/?$",RegexOptions.IgnoreCase);
        static object Get(string path) {
            string a=Environment.GetEnvironmentVariable("ONSHAPE_ACCESS_KEY",EnvironmentVariableTarget.User);
            string b=Environment.GetEnvironmentVariable("ONSHAPE_SECRET_KEY",EnvironmentVariableTarget.User);
            if(String.IsNullOrWhiteSpace(a)||String.IsNullOrWhiteSpace(b)) throw new InvalidOperationException("Onshape import requires ONSHAPE_ACCESS_KEY and ONSHAPE_SECRET_KEY in your Windows user environment.");
            var req=(HttpWebRequest)WebRequest.Create(Host+"/api/v10/"+path);
            req.AllowAutoRedirect=false;
            req.Timeout=90000; req.ReadWriteTimeout=90000;
            req.AutomaticDecompression=DecompressionMethods.GZip|DecompressionMethods.Deflate;
            req.Accept="application/json";
            req.Headers[HttpRequestHeader.Authorization]="Basic "+Convert.ToBase64String(Encoding.UTF8.GetBytes(a+":"+b));
            using (var resp=(HttpWebResponse)req.GetResponse()) {
                if(resp.StatusCode!=HttpStatusCode.OK) throw new IOException("Onshape returned HTTP "+(int)resp.StatusCode+".");
                using(var reader=new StreamReader(resp.GetResponseStream())) return Library.Json().DeserializeObject(reader.ReadToEnd());
            }
        }
        static string ImageString(object value) {
            var str=value as string;
            if(str!=null) {
                if(str.StartsWith("data:image/",StringComparison.OrdinalIgnoreCase)) str=str.Substring(str.IndexOf(',')+1);
                return str.Length>120 ? str : null;
            }
            var seq=value as IEnumerable;
            if(seq!=null) foreach(var item in seq) { var found=ImageString(item); if(found!=null) return found; }
            return null;
        }
        public static Review Import(string address,string title) {
            Uri uri;
            if(!Uri.TryCreate(address,UriKind.Absolute,out uri) || uri.Scheme!="https" || uri.Host!="cad.onshape.com" || !uri.IsDefaultPort || uri.UserInfo.Length!=0)
                throw new ArgumentException("Paste a tab link from https://cad.onshape.com.");
            var match=TabPath.Match(uri.AbsolutePath);
            if(!match.Success) throw new ArgumentException("Open a Part Studio or Assembly tab and copy its full URL, including /e/ and the tab ID.");
            string doc="d/"+match.Groups[1].Value, version=match.Groups[2].Value+"/"+match.Groups[3].Value, eid=match.Groups[4].Value;
            if(version[0]!='m') {
                var info=(Dictionary<string,object>)Get("documents/"+doc+"/"+version+"/currentmicroversion");
                string micro=Convert.ToString(info["microversion"]);
                if(!Regex.IsMatch(micro,"^[a-f0-9]{24}$")) throw new InvalidDataException("Onshape returned an invalid revision.");
                version="m/"+micro;
            }
            var elements=(object[])Get("documents/"+doc+"/"+version+"/elements");
            var tab=elements.Cast<Dictionary<string,object>>().FirstOrDefault(x=>Convert.ToString(x["id"])==eid);
            if(tab==null) throw new InvalidDataException("The tab was not found in this document revision.");
            string kind=Convert.ToString(tab["elementType"]), api;
            if(kind=="PARTSTUDIO") api="partstudios"; else if(kind=="ASSEMBLY") api="assemblies"; else throw new InvalidDataException("Choose a Part Studio or Assembly tab.");
            var query=HttpUtility.ParseQueryString(uri.Query);
            string extra="";
            foreach(string key in new[]{"configuration","displayStateId","explodedViewId"}) {
                if(key!="configuration" && api!="assemblies") continue;
                if(!String.IsNullOrEmpty(query[key])) extra+="&"+key+"="+Uri.EscapeDataString(query[key]);
            }
            string revision=Host+"/documents/"+match.Groups[1].Value+"/"+version+"/e/"+eid+(extra.Length>0?"?"+extra.Substring(1):"");
            return Library.Create(title??Convert.ToString(tab["name"]),revision,(dir,r)=>{
                for(int i=0;i<Mesh.Names.Length;i++) {
                    string view=i==0?"0.70710678,0.70710678,0,0,-0.40824829,0.40824829,0.81649658,0,0.57735027,-0.57735027,0.57735027,0":i==4?"back":Mesh.Names[i].ToLowerInvariant();
                    var result=(Dictionary<string,object>)Get(api+"/"+doc+"/"+version+"/e/"+eid+"/shadedviews?viewMatrix="+view+"&outputWidth=1440&outputHeight=1000&pixelSize=0&edges=show"+extra);
                    var data=ImageString(result["images"]);
                    if(data==null) throw new InvalidDataException("Onshape returned an empty "+Mesh.Names[i]+" view.");
                    using(var stream=new MemoryStream(Convert.FromBase64String(data)))
                    using(var input=new Bitmap(stream))
                    using(var bitmap=FrameImage(input)) {
                        r.Views.Add(Library.WriteImage(dir,Mesh.Names[i],bitmap,revision));
                    }
                }
            });
        }
        // Onshape sizes the geometry to touch the image boundary. Keep all returned pixels
        // and add room for arrows and notes around the silhouette.
        internal static Bitmap FrameImage(Bitmap input) {
            int padX=Math.Max(1,input.Width/16),padY=Math.Max(1,input.Height/16);
            var sheet=new Bitmap(input.Width+2*padX,input.Height+2*padY);
            using(var g=Graphics.FromImage(sheet)) { g.Clear(Color.White);g.DrawImage(input,padX,padY,input.Width,input.Height); }
            return sheet;
        }
    }
}
