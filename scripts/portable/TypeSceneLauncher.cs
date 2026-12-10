using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Threading;
using System.Windows.Forms;

namespace TypeScenePortable
{
    internal static class Program
    {
        private const int PreferredPort = 5567;
        private const string MutexName = "Local\\TypeScenePortableLauncher";

        [STAThread]
        private static int Main(string[] args)
        {
            bool smokeCheck = false;
            foreach (string arg in args)
            {
                if (string.Equals(arg, "--smoke-check", StringComparison.OrdinalIgnoreCase))
                {
                    smokeCheck = true;
                }
            }

            string baseDir = AppDomain.CurrentDomain.BaseDirectory;
            string webRoot = Path.GetFullPath(Path.Combine(baseDir, "app"));
            string portFile = Path.Combine(baseDir, ".typescene-port");

            if (!Directory.Exists(webRoot))
            {
                if (!smokeCheck)
                {
                    MessageBox.Show(
                        "未找到内置网页目录 (app/)，请确认压缩包已完整解压后再启动 TypeScene.exe。",
                        "TypeScene",
                        MessageBoxButtons.OK,
                        MessageBoxIcon.Error
                    );
                }
                return 2;
            }

            if (smokeCheck)
            {
                return RunSmokeCheck(webRoot, baseDir);
            }

            bool createdNew;
            using (Mutex mutex = new Mutex(true, MutexName, out createdNew))
            {
                if (!createdNew)
                {
                    int runningPort = ReadRunningPort(portFile);
                    OpenAppWindow("http://127.0.0.1:" + runningPort + "/");
                    return 0;
                }

                StaticHttpServer server = new StaticHttpServer(webRoot);
                int port;
                try
                {
                    port = server.Start(PreferredPort, true);
                    TryWritePortFile(portFile, port);
                }
                catch (Exception ex)
                {
                    MessageBox.Show(
                        "本地服务启动失败：" + ex.Message,
                        "TypeScene",
                        MessageBoxButtons.OK,
                        MessageBoxIcon.Error
                    );
                    return 1;
                }

                string url = "http://127.0.0.1:" + port + "/";

                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);

                using (TrayAppContext context = new TrayAppContext(server, url, portFile))
                {
                    OpenAppWindow(url);
                    Application.Run(context);
                }

                TryDeleteFile(portFile);
                GC.KeepAlive(mutex);
                return 0;
            }
        }

        private static int RunSmokeCheck(string webRoot, string baseDir)
        {
            StaticHttpServer server = new StaticHttpServer(webRoot);
            string logPath = Path.Combine(baseDir, ".smoke-check.log");
            try
            {
                int port = server.Start(0, false);
                string homeStatus = ProbeUrl("http://127.0.0.1:" + port + "/");
                string scenesStatus = ProbeUrl("http://127.0.0.1:" + port + "/dicts/en/scenes/campus_scenes.json");
                string summary = string.Format(
                    CultureInfo.InvariantCulture,
                    "OK port={0} home={1} scenes={2}",
                    port,
                    homeStatus,
                    scenesStatus
                );
                File.WriteAllText(logPath, summary + Environment.NewLine, Encoding.UTF8);
                return (homeStatus == "200" && scenesStatus == "200") ? 0 : 3;
            }
            catch (Exception ex)
            {
                try { File.WriteAllText(logPath, "ERR " + ex.Message + Environment.NewLine, Encoding.UTF8); } catch { }
                return 4;
            }
            finally
            {
                server.Stop();
            }
        }

        private static string ProbeUrl(string url)
        {
            HttpWebRequest req = (HttpWebRequest)WebRequest.Create(url);
            req.Method = "GET";
            req.Timeout = 5000;
            using (HttpWebResponse resp = (HttpWebResponse)req.GetResponse())
            using (Stream s = resp.GetResponseStream())
            {
                byte[] buf = new byte[1024];
                while (s != null && s.Read(buf, 0, buf.Length) > 0) { }
                return ((int)resp.StatusCode).ToString(CultureInfo.InvariantCulture);
            }
        }

        private static int ReadRunningPort(string portFile)
        {
            try
            {
                if (File.Exists(portFile))
                {
                    string text = File.ReadAllText(portFile).Trim();
                    int p;
                    if (int.TryParse(text, out p) && p > 0 && p <= 65535)
                    {
                        return p;
                    }
                }
            }
            catch { }
            return PreferredPort;
        }

        private static void TryWritePortFile(string portFile, int port)
        {
            try { File.WriteAllText(portFile, port.ToString(CultureInfo.InvariantCulture)); } catch { }
        }

        private static void TryDeleteFile(string path)
        {
            try { if (File.Exists(path)) File.Delete(path); } catch { }
        }

        internal static void OpenAppWindow(string url)
        {
            string browser = FindAppBrowser();
            if (browser != null)
            {
                try
                {
                    ProcessStartInfo psi = new ProcessStartInfo
                    {
                        FileName = browser,
                        Arguments = "--app=" + url,
                        UseShellExecute = false
                    };
                    Process.Start(psi);
                    return;
                }
                catch { }
            }
            OpenDefaultBrowser(url);
        }

        internal static void OpenDefaultBrowser(string url)
        {
            try
            {
                Process.Start(new ProcessStartInfo
                {
                    FileName = url,
                    UseShellExecute = true
                });
            }
            catch { }
        }

        private static string FindAppBrowser()
        {
            string[] roots = new[]
            {
                Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),
                Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86),
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData)
            };

            string[] relPaths = new[]
            {
                Path.Combine("Microsoft", "Edge", "Application", "msedge.exe"),
                Path.Combine("Google", "Chrome", "Application", "chrome.exe")
            };

            foreach (string rel in relPaths)
            {
                foreach (string root in roots)
                {
                    if (string.IsNullOrEmpty(root)) continue;
                    string candidate = Path.Combine(root, rel);
                    if (File.Exists(candidate)) return candidate;
                }
            }
            return null;
        }
    }

    internal sealed class TrayAppContext : ApplicationContext
    {
        private readonly StaticHttpServer _server;
        private readonly string _url;
        private readonly string _portFile;
        private readonly NotifyIcon _trayIcon;

        public TrayAppContext(StaticHttpServer server, string url, string portFile)
        {
            _server = server;
            _url = url;
            _portFile = portFile;

            ContextMenuStrip menu = new ContextMenuStrip();
            menu.Items.Add("打开 TypeScene 窗口", null, (s, e) => Program.OpenAppWindow(_url));
            menu.Items.Add("在默认浏览器中打开", null, (s, e) => Program.OpenDefaultBrowser(_url));
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("退出 TypeScene", null, (s, e) => ExitApp());

            Icon appIcon = null;
            try { appIcon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }

            _trayIcon = new NotifyIcon
            {
                Icon = appIcon ?? SystemIcons.Application,
                Text = "TypeScene (运行中)",
                ContextMenuStrip = menu,
                Visible = true
            };
            _trayIcon.DoubleClick += (s, e) => Program.OpenAppWindow(_url);
        }

        private void ExitApp()
        {
            _trayIcon.Visible = false;
            _trayIcon.Dispose();
            _server.Stop();
            try { if (File.Exists(_portFile)) File.Delete(_portFile); } catch { }
            ExitThread();
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing)
            {
                _trayIcon.Visible = false;
                _trayIcon.Dispose();
                _server.Stop();
            }
            base.Dispose(disposing);
        }
    }

    internal sealed class StaticHttpServer
    {
        private static readonly Dictionary<string, string> MimeTypes = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
        {
            { ".html", "text/html; charset=utf-8" },
            { ".js", "text/javascript; charset=utf-8" },
            { ".mjs", "text/javascript; charset=utf-8" },
            { ".css", "text/css; charset=utf-8" },
            { ".json", "application/json; charset=utf-8" },
            { ".webmanifest", "application/manifest+json; charset=utf-8" },
            { ".svg", "image/svg+xml" },
            { ".png", "image/png" },
            { ".jpg", "image/jpeg" },
            { ".jpeg", "image/jpeg" },
            { ".gif", "image/gif" },
            { ".webp", "image/webp" },
            { ".ico", "image/x-icon" },
            { ".woff", "font/woff" },
            { ".woff2", "font/woff2" },
            { ".ttf", "font/ttf" },
            { ".mp3", "audio/mpeg" },
            { ".wav", "audio/wav" },
            { ".ogg", "audio/ogg" },
            { ".txt", "text/plain; charset=utf-8" },
            { ".xml", "application/xml; charset=utf-8" }
        };

        private readonly string _root;
        private readonly string _rootWithSep;
        private TcpListener _listener;
        private Thread _acceptThread;
        private volatile bool _running;

        public StaticHttpServer(string root)
        {
            _root = Path.GetFullPath(root);
            _rootWithSep = _root.EndsWith(Path.DirectorySeparatorChar.ToString())
                ? _root
                : _root + Path.DirectorySeparatorChar;
        }

        public int Start(int preferredPort, bool fallbackEphemeral)
        {
            try
            {
                _listener = new TcpListener(IPAddress.Loopback, preferredPort);
                _listener.Start();
            }
            catch (SocketException)
            {
                if (!fallbackEphemeral || preferredPort == 0) throw;
                _listener = new TcpListener(IPAddress.Loopback, 0);
                _listener.Start();
            }

            int boundPort = ((IPEndPoint)_listener.LocalEndpoint).Port;
            _running = true;
            _acceptThread = new Thread(AcceptLoop) { IsBackground = true };
            _acceptThread.Start();
            return boundPort;
        }

        public void Stop()
        {
            _running = false;
            try { if (_listener != null) _listener.Stop(); } catch { }
        }

        private void AcceptLoop()
        {
            while (_running)
            {
                try
                {
                    TcpClient client = _listener.AcceptTcpClient();
                    ThreadPool.QueueUserWorkItem(_ => HandleClient(client));
                }
                catch
                {
                    if (!_running) break;
                }
            }
        }

        private void HandleClient(TcpClient client)
        {
            using (client)
            {
                client.ReceiveTimeout = 10000;
                client.SendTimeout = 15000;
                NetworkStream stream;
                try { stream = client.GetStream(); }
                catch { return; }

                using (stream)
                {
                    try
                    {
                        string requestLine;
                        Dictionary<string, string> headers;
                        if (!ReadHttpRequest(stream, out requestLine, out headers)) return;

                        string[] parts = requestLine.Split(' ');
                        if (parts.Length < 2)
                        {
                            WriteSimpleResponse(stream, 400, "Bad Request");
                            return;
                        }

                        string method = parts[0].ToUpperInvariant();
                        if (method != "GET" && method != "HEAD")
                        {
                            WriteSimpleResponse(stream, 405, "Method Not Allowed");
                            return;
                        }

                        string rawTarget = parts[1];
                        int qIdx = rawTarget.IndexOf('?');
                        string rawPath = qIdx >= 0 ? rawTarget.Substring(0, qIdx) : rawTarget;
                        string pathname = Uri.UnescapeDataString(rawPath);
                        if (string.IsNullOrEmpty(pathname) || pathname[0] != '/') pathname = "/" + pathname;

                        bool isFallback;
                        string filePath = ResolveFile(pathname, out isFallback);
                        if (filePath == null)
                        {
                            WriteSimpleResponse(stream, 404, "Not Found");
                            return;
                        }

                        SendFile(stream, filePath, pathname, isFallback, method == "HEAD", headers);
                    }
                    catch { }
                }
            }
        }

        private static bool ReadHttpRequest(NetworkStream stream, out string requestLine, out Dictionary<string, string> headers)
        {
            requestLine = null;
            headers = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);

            List<byte> headerBytes = new List<byte>(1024);
            int matched = 0;
            while (headerBytes.Count < 65536)
            {
                int b = stream.ReadByte();
                if (b < 0) break;
                headerBytes.Add((byte)b);

                if ((matched == 0 || matched == 2) && b == '\r') matched++;
                else if ((matched == 1 || matched == 3) && b == '\n') matched++;
                else matched = (b == '\r') ? 1 : 0;

                if (matched == 4) break;
            }

            if (headerBytes.Count == 0) return false;

            string headerText = Encoding.ASCII.GetString(headerBytes.ToArray());
            string[] lines = headerText.Split(new[] { "\r\n" }, StringSplitOptions.RemoveEmptyEntries);
            if (lines.Length == 0) return false;

            requestLine = lines[0];
            for (int i = 1; i < lines.Length; i++)
            {
                int colon = lines[i].IndexOf(':');
                if (colon > 0)
                {
                    string key = lines[i].Substring(0, colon).Trim();
                    string val = lines[i].Substring(colon + 1).Trim();
                    headers[key] = val;
                }
            }
            return true;
        }

        private string ResolveFile(string pathname, out bool isFallback)
        {
            isFallback = false;
            string trimmed = pathname.TrimStart('/').Replace('/', Path.DirectorySeparatorChar);
            string candidate = Path.GetFullPath(Path.Combine(_root, trimmed));

            if (candidate != _root && !candidate.StartsWith(_rootWithSep, StringComparison.OrdinalIgnoreCase))
            {
                return null;
            }

            if (File.Exists(candidate)) return candidate;

            if (Directory.Exists(candidate))
            {
                string dirIndex = Path.Combine(candidate, "index.html");
                if (File.Exists(dirIndex)) return dirIndex;
            }

            if (Path.GetExtension(candidate).Length == 0)
            {
                string htmlFile = candidate + ".html";
                if (File.Exists(htmlFile)) return htmlFile;
            }

            // SPA fallback for client routes (skip explicit asset paths)
            string ext = Path.GetExtension(pathname);
            if (string.IsNullOrEmpty(ext))
            {
                string spa200 = Path.Combine(_root, "200.html");
                if (File.Exists(spa200))
                {
                    isFallback = true;
                    return spa200;
                }
                string rootIndex = Path.Combine(_root, "index.html");
                if (File.Exists(rootIndex))
                {
                    isFallback = true;
                    return rootIndex;
                }
            }

            return null;
        }

        private static string GetMimeType(string filePath)
        {
            string ext = Path.GetExtension(filePath);
            string mime;
            return MimeTypes.TryGetValue(ext, out mime) ? mime : "application/octet-stream";
        }

        private static string GetCacheControl(string pathname, string filePath)
        {
            if (pathname.StartsWith("/_nuxt/", StringComparison.OrdinalIgnoreCase))
            {
                return "public, max-age=31536000, immutable";
            }
            string ext = Path.GetExtension(filePath);
            if (string.Equals(ext, ".html", StringComparison.OrdinalIgnoreCase) ||
                string.Equals(ext, ".json", StringComparison.OrdinalIgnoreCase))
            {
                return "no-cache";
            }
            return "public, max-age=3600";
        }

        private static void SendFile(
            NetworkStream stream,
            string filePath,
            string pathname,
            bool isFallback,
            bool headOnly,
            Dictionary<string, string> reqHeaders)
        {
            FileInfo info = new FileInfo(filePath);
            long total = info.Length;
            string contentType = GetMimeType(filePath);
            string cacheControl = GetCacheControl(pathname, filePath);

            long start = 0;
            long end = total - 1;
            bool isPartial = false;

            string rangeHeader;
            if (!isFallback && total > 0 && reqHeaders.TryGetValue("Range", out rangeHeader))
            {
                long rStart, rEnd;
                if (TryParseRange(rangeHeader, total, out rStart, out rEnd))
                {
                    start = rStart;
                    end = rEnd;
                    isPartial = true;
                }
                else
                {
                    byte[] hdr = Encoding.ASCII.GetBytes(
                        "HTTP/1.1 416 Range Not Satisfiable\r\n" +
                        "Content-Range: bytes */" + total + "\r\n" +
                        "Connection: close\r\n\r\n"
                    );
                    stream.Write(hdr, 0, hdr.Length);
                    return;
                }
            }

            long length = end >= start ? (end - start + 1) : 0;
            StringBuilder sb = new StringBuilder();
            sb.Append(isPartial ? "HTTP/1.1 206 Partial Content\r\n" : "HTTP/1.1 200 OK\r\n");
            sb.Append("Content-Type: ").Append(contentType).Append("\r\n");
            sb.Append("Content-Length: ").Append(length).Append("\r\n");
            sb.Append("Accept-Ranges: bytes\r\n");
            sb.Append("Cache-Control: ").Append(cacheControl).Append("\r\n");
            if (isPartial)
            {
                sb.AppendFormat(CultureInfo.InvariantCulture, "Content-Range: bytes {0}-{1}/{2}\r\n", start, end, total);
            }
            sb.Append("Connection: close\r\n\r\n");

            byte[] headerBytes = Encoding.ASCII.GetBytes(sb.ToString());
            stream.Write(headerBytes, 0, headerBytes.Length);

            if (headOnly || length == 0) return;

            using (FileStream fs = new FileStream(filePath, FileMode.Open, FileAccess.Read, FileShare.Read))
            {
                if (start > 0) fs.Seek(start, SeekOrigin.Begin);
                byte[] buffer = new byte[65536];
                long remaining = length;
                while (remaining > 0)
                {
                    int toRead = (int)Math.Min(buffer.Length, remaining);
                    int read = fs.Read(buffer, 0, toRead);
                    if (read <= 0) break;
                    stream.Write(buffer, 0, read);
                    remaining -= read;
                }
            }
        }

        private static bool TryParseRange(string header, long total, out long start, out long end)
        {
            start = 0;
            end = total - 1;
            if (string.IsNullOrEmpty(header)) return false;
            string s = header.Trim();
            if (!s.StartsWith("bytes=", StringComparison.OrdinalIgnoreCase)) return false;
            string spec = s.Substring(6);
            int comma = spec.IndexOf(',');
            if (comma >= 0) spec = spec.Substring(0, comma);
            int dash = spec.IndexOf('-');
            if (dash < 0) return false;

            string left = spec.Substring(0, dash).Trim();
            string right = spec.Substring(dash + 1).Trim();

            if (left.Length == 0 && right.Length == 0) return false;

            if (left.Length == 0)
            {
                long suffix;
                if (!long.TryParse(right, out suffix) || suffix <= 0) return false;
                start = Math.Max(0, total - suffix);
                end = total - 1;
                return start <= end;
            }

            if (!long.TryParse(left, out start) || start < 0 || start >= total) return false;
            if (right.Length == 0)
            {
                end = total - 1;
                return true;
            }
            if (!long.TryParse(right, out end) || end < start) return false;
            end = Math.Min(end, total - 1);
            return true;
        }

        private static void WriteSimpleResponse(NetworkStream stream, int code, string message)
        {
            byte[] body = Encoding.UTF8.GetBytes(message);
            byte[] header = Encoding.ASCII.GetBytes(
                "HTTP/1.1 " + code + " " + message + "\r\n" +
                "Content-Type: text/plain; charset=utf-8\r\n" +
                "Content-Length: " + body.Length + "\r\n" +
                "Connection: close\r\n\r\n"
            );
            stream.Write(header, 0, header.Length);
            stream.Write(body, 0, body.Length);
        }
    }
}
