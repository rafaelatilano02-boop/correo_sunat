using System;
using System.ComponentModel;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: System.Reflection.AssemblyTitle("Signum SOL")]
[assembly: System.Reflection.AssemblyProduct("Signum SOL")]

// Arranca el panel web en 127.0.0.1, abre el navegador y queda junto al reloj.
static class Lanzador
{
    static string raiz, web, php;
    static int puerto;
    static Process servidor;
    static IntPtr trabajo;
    static bool silencioso;
    static Form espera;

    [STAThread]
    static int Main(string[] args)
    {
        Application.EnableVisualStyles();
        raiz = Comun.Carpeta(AppDomain.CurrentDomain.BaseDirectory);
        if (args.Length > 0 && args[0] == "/desinstalar")
        {
            // Un exe no puede borrarse a sí mismo: continúa desde una copia temporal.
            string copia = Path.Combine(Path.GetTempPath(), "SignumSOL_desinstalar_" + Guid.NewGuid().ToString("N") + ".exe");
            File.Copy(Application.ExecutablePath, copia);
            string extra = Array.IndexOf(args, "/silencioso") >= 0 ? " /silencioso" : "";
            Process.Start(new ProcessStartInfo(copia, "/borrar \"" + raiz + "\"" + extra) { UseShellExecute = false });
            return 0;
        }
        if (args.Length > 1 && args[0] == "/borrar")
        {
            return Desinstalar(Comun.Carpeta(args[1]), Array.IndexOf(args, "/silencioso") >= 0);
        }
        // Solo para pruebas: sin ventanas, navegador ni icono.
        silencioso = Array.IndexOf(args, "/prueba") >= 0;
        web = Path.Combine(raiz, "web");
        php = Path.Combine(raiz, @"php\php.exe");

        using (Mutex unico = new Mutex(false, @"Local\" + Comun.Id(raiz)))
        {
            bool primero;
            try { primero = unico.WaitOne(0); } catch (AbandonedMutexException) { primero = true; }
            if (!primero)
            {
                string f = Path.Combine(web, @"storage\puerto.txt");
                if (!silencioso && File.Exists(f)) { Process.Start("http://127.0.0.1:" + int.Parse(File.ReadAllText(f))); }
                return 0;
            }
            using (EventWaitHandle salir = new EventWaitHandle(false, EventResetMode.ManualReset, @"Local\" + Comun.Id(raiz) + "_salir"))
            {
                salir.Reset();
                try
                {
                    Esperar(true);
                    if (!Preparar()) { return 1; }
                    Servir(salir);
                    return 0;
                }
                catch (Exception e)
                {
                    Esperar(false);
                    Anotar(e.ToString());
                    if (!silencioso)
                    {
                        MessageBox.Show(e.Message + "\n\nDetalle en web\\storage\\logs\\programa.log",
                            Comun.Nombre, MessageBoxButtons.OK, MessageBoxIcon.Error);
                    }
                    return 1;
                }
                finally
                {
                    Detener();
                    unico.ReleaseMutex();
                }
            }
        }
    }

    // El primer arranque puede tardar: mostrar que el programa ya se está abriendo.
    static void Esperar(bool ver)
    {
        if (silencioso) { return; }
        if (espera != null) { espera.Dispose(); espera = null; }
        if (!ver) { return; }
        espera = new Form { FormBorderStyle = FormBorderStyle.None, StartPosition = FormStartPosition.CenterScreen,
            ClientSize = new Size(320, 90), BackColor = Color.FromArgb(20, 92, 120), ShowInTaskbar = false };
        espera.Controls.Add(new Label { Text = "Abriendo Signum SOL…", ForeColor = Color.White, Dock = DockStyle.Fill,
            Font = new Font("Segoe UI", 13f), TextAlign = ContentAlignment.MiddleCenter });
        espera.Show();
        espera.Refresh();
    }

    static bool Preparar()
    {
        foreach (string d in new[] { @"storage\framework\views", @"storage\framework\sessions",
                 @"storage\framework\cache\data", @"storage\logs", @"storage\app", @"bootstrap\cache" })
        {
            Directory.CreateDirectory(Path.Combine(web, d));
        }
        // La carpeta .venv apunta al Python incluido, esté donde esté la instalación.
        File.WriteAllText(Path.Combine(raiz, @".venv\pyvenv.cfg"),
            "home = " + Path.Combine(raiz, "python") + "\ninclude-system-site-packages = false\nversion = "
            + File.ReadAllText(Path.Combine(raiz, @"python\version.txt")).Trim() + "\n", new UTF8Encoding(false));

        CrearTrabajo();
        ElegirPuerto();
        string env = Path.Combine(web, ".env");
        string db = Path.Combine(web, @"database\signum.sqlite");
        if (!File.Exists(env))
        {
            if (File.Exists(db) && new FileInfo(db).Length > 0)
            {
                throw new InvalidOperationException("Hay una base de datos sin su archivo de claves (web\\.env). "
                    + "Restaura el .env original para no perder las claves SOL guardadas.");
            }
            string temporal = env + ".nuevo";
            byte[] azar = new byte[32];
            using (var rng = System.Security.Cryptography.RandomNumberGenerator.Create()) { rng.GetBytes(azar); }
            string texto = File.ReadAllText(Path.Combine(web, ".env.example"));
            string nuevo = System.Text.RegularExpressions.Regex.Replace(texto, @"(?m)^APP_KEY=[^\r\n]*",
                "APP_KEY=base64:" + Convert.ToBase64String(azar));
            if (nuevo == texto) { throw new InvalidOperationException("No se pudo crear la clave de esta instalación."); }
            File.WriteAllText(temporal, nuevo, new UTF8Encoding(false));
            File.Move(temporal, env);
        }
        if (!File.Exists(db)) { File.WriteAllBytes(db, new byte[0]); }
        if (Artisan("migrate --force", null) != 0) { throw new InvalidOperationException("No se pudo preparar la base de datos."); }

        int falta = Artisan("signum:admin --falta", null);
        if (falta == 0) { return true; }
        if (falta != 3) { throw new InvalidOperationException("No se pudo revisar el usuario administrador."); }
        if (silencioso) { return true; }
        Esperar(false);
        while (true)
        {
            using (VentanaAdmin v = new VentanaAdmin())
            {
                if (v.ShowDialog() != DialogResult.OK) { return false; }
                string json = new JavaScriptSerializer().Serialize(new { email = v.Correo, password = v.Clave });
                if (Artisan("signum:admin --entrada", json) == 0) { Esperar(true); return true; }
                MessageBox.Show("No se pudo crear el administrador. Revisa el correo y la contraseña.", Comun.Nombre,
                    MessageBoxButtons.OK, MessageBoxIcon.Warning);
            }
        }
    }

    static void Servir(EventWaitHandle salir)
    {
        servidor = Iniciar("-S 127.0.0.1:" + puerto + " -t public", false);
        string url = "http://127.0.0.1:" + puerto;
        bool listo = false;
        for (int i = 0; i < 120 && !listo && !servidor.HasExited; i++)
        {
            try
            {
                HttpWebRequest r = (HttpWebRequest)WebRequest.Create(url + "/up");
                r.Proxy = null;
                r.Timeout = 5000;
                using (HttpWebResponse x = (HttpWebResponse)r.GetResponse()) { listo = x.StatusCode == HttpStatusCode.OK; }
            }
            catch (WebException) { Thread.Sleep(250); }
        }
        if (!listo) { throw new InvalidOperationException("El panel no pudo iniciar en esta PC."); }
        File.WriteAllText(Path.Combine(web, @"storage\puerto.txt"), puerto.ToString());

        if (silencioso)
        {
            while (!salir.WaitOne(500)) { if (servidor.HasExited) { throw new InvalidOperationException("El panel se cerró."); } }
            return;
        }
        Esperar(false);
        Process.Start(url);
        using (NotifyIcon icono = new NotifyIcon())
        using (System.Windows.Forms.Timer reloj = new System.Windows.Forms.Timer())
        {
            icono.Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            icono.Text = Comun.Nombre;
            icono.ContextMenu = new ContextMenu(new[] {
                new MenuItem("Abrir Signum SOL", delegate { Process.Start(url); }),
                new MenuItem("Salir", delegate { Application.Exit(); })
            });
            icono.DoubleClick += delegate { Process.Start(url); };
            icono.Visible = true;
            icono.ShowBalloonTip(5000, Comun.Nombre, "El programa está abierto. Para cerrarlo usa este icono, junto al reloj.", ToolTipIcon.Info);
            bool caido = false;
            reloj.Interval = 500;
            reloj.Tick += delegate
            {
                if (servidor.HasExited) { caido = true; }
                if (caido || salir.WaitOne(0)) { reloj.Stop(); Application.Exit(); }
            };
            reloj.Start();
            Application.Run();
            icono.Visible = false;
            if (caido) { throw new InvalidOperationException("El panel se cerró de forma inesperada. Vuelve a abrir Signum SOL."); }
        }
    }

    static void ElegirPuerto()
    {
        // 8181 a 8184 ya se usan en desarrollo.
        for (puerto = 8190; puerto < 8210; puerto++)
        {
            TcpListener l = new TcpListener(IPAddress.Loopback, puerto);
            l.ExclusiveAddressUse = true;
            try { l.Start(); l.Stop(); return; } catch (SocketException) { }
        }
        throw new InvalidOperationException("No hay un puerto libre para el panel.");
    }

    static Process Iniciar(string argumentos, bool entrada)
    {
        string dirPhp = Path.GetDirectoryName(php);
        string opciones = "-c \"" + dirPhp + "\" -d extension_dir=\"" + Path.Combine(dirPhp, "ext")
            + "\" -d error_log=\"" + Path.Combine(web, @"storage\logs\php.log") + "\" ";
        ProcessStartInfo p = new ProcessStartInfo(php, opciones + argumentos);
        p.WorkingDirectory = web;
        p.UseShellExecute = false;
        p.CreateNoWindow = true;
        p.RedirectStandardInput = entrada;
        var e = p.EnvironmentVariables;
        foreach (string n in new[] { "PYTHONHOME", "PYTHONPATH", "PHPRC", "PHP_INI_SCAN_DIR", "DB_URL", "APP_KEY",
                 "SIGNUM_VPS_SYNC", "SIGNUM_WEB_MARIADB", "SIGNUM_TRUST_PROXY", "SIGNUM_VISUAL_DIAG" }) { e.Remove(n); }
        string sys = Environment.GetFolderPath(Environment.SpecialFolder.System);
        e["PATH"] = dirPhp + ";" + sys + ";" + Path.GetDirectoryName(sys);
        e["APP_ENV"] = "production";
        e["APP_DEBUG"] = "false";
        e["APP_URL"] = "http://127.0.0.1:" + puerto;
        e["LOG_LEVEL"] = "warning";
        e["SESSION_COOKIE"] = "signum_sol_pc";
        e["SESSION_ENCRYPT"] = "true";
        e["DB_CONNECTION"] = "sqlite";
        e["DB_DATABASE"] = Path.Combine(web, @"database\signum.sqlite");
        e["SIGNUM_SUNAT_LOCAL"] = "true";
        e["PLAYWRIGHT_BROWSERS_PATH"] = Path.Combine(raiz, "navegadores");
        Process x = Process.Start(p);
        if (!AssignProcessToJobObject(trabajo, x.Handle)) { x.Kill(); throw new Win32Exception(); }
        return x;
    }

    static int Artisan(string orden, string entrada)
    {
        using (Process x = Iniciar("artisan " + orden + " --no-interaction --quiet", true))
        {
            if (entrada != null)
            {
                byte[] b = new UTF8Encoding(false).GetBytes(entrada);
                x.StandardInput.BaseStream.Write(b, 0, b.Length);
                x.StandardInput.BaseStream.Flush();
            }
            x.StandardInput.Close();
            if (!x.WaitForExit(300000)) { x.Kill(); return -1; }
            return x.ExitCode;
        }
    }

    static void Detener()
    {
        // Cerrar el grupo termina también Python y Chromium si había una revisión en curso.
        if (trabajo != IntPtr.Zero) { CloseHandle(trabajo); trabajo = IntPtr.Zero; }
        if (servidor != null) { servidor.WaitForExit(10000); }
        try { File.Delete(Path.Combine(web, @"storage\puerto.txt")); } catch (IOException) { }
    }

    static void Anotar(string texto)
    {
        try
        {
            string dir = Path.Combine(web, @"storage\logs");
            Directory.CreateDirectory(dir);
            File.AppendAllText(Path.Combine(dir, "programa.log"), DateTime.Now.ToString("s") + " " + texto + Environment.NewLine);
        }
        catch (Exception) { }
    }

    static int Desinstalar(string dir, bool sinPreguntar)
    {
        // La marca evita borrar carpetas que no pertenecen al programa.
        if (!File.Exists(Path.Combine(dir, "version.txt")) || !File.Exists(Path.Combine(dir, Comun.Exe))) { return 1; }
        bool datos = false;
        if (!sinPreguntar)
        {
            if (MessageBox.Show("¿Quitar Signum SOL de esta PC?", Comun.Nombre, MessageBoxButtons.YesNo,
                    MessageBoxIcon.Question) != DialogResult.Yes) { return 0; }
            datos = MessageBox.Show("¿Borrar también los clientes, claves SOL y correos guardados en esta PC?\n\n"
                + "Esto no se puede deshacer. Elige No para conservarlos.", Comun.Nombre, MessageBoxButtons.YesNo,
                MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2) == DialogResult.Yes;
        }
        try
        {
            if (!Comun.Cerrar(dir)) { throw new IOException("Signum SOL sigue abierto. Ciérralo y vuelve a intentar."); }
            foreach (string r in Comun.Codigo) { Comun.Borrar(Path.Combine(dir, r)); }
            if (datos)
            {
                foreach (string r in new[] { @"web\.env", @"web\database", @"web\storage", "storage", "logs" })
                {
                    Comun.Borrar(Path.Combine(dir, r));
                }
            }
            foreach (string r in new[] { @"web\database", "web", "" })
            {
                string d = Path.Combine(dir, r);
                if (Directory.Exists(d) && Directory.GetFileSystemEntries(d).Length == 0) { Directory.Delete(d); }
            }
            using (RegistryKey k = Registry.CurrentUser.OpenSubKey(Comun.ClaveDesinstalar))
            {
                // Solo retirar accesos si apuntan a esta carpeta.
                if (k != null && string.Equals(k.GetValue("InstallLocation") as string, dir, StringComparison.OrdinalIgnoreCase))
                {
                    foreach (Environment.SpecialFolder f in new[] { Environment.SpecialFolder.DesktopDirectory, Environment.SpecialFolder.Programs })
                    {
                        Comun.Borrar(Path.Combine(Environment.GetFolderPath(f), Comun.Nombre + ".lnk"));
                    }
                    k.Close();
                    Registry.CurrentUser.DeleteSubKeyTree(Comun.ClaveDesinstalar, false);
                }
            }
            if (!sinPreguntar) { MessageBox.Show("Signum SOL se quitó de esta PC.", Comun.Nombre); }
            return 0;
        }
        catch (Exception e)
        {
            if (!sinPreguntar) { MessageBox.Show(e.Message, Comun.Nombre, MessageBoxButtons.OK, MessageBoxIcon.Error); }
            return 1;
        }
    }

    // Grupo de procesos de Windows: al cerrarse, no deja procesos sueltos.
    static void CrearTrabajo()
    {
        trabajo = CreateJobObject(IntPtr.Zero, null);
        Limites l = new Limites();
        l.LimitFlags = 0x2000; // JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if (trabajo == IntPtr.Zero || !SetInformationJobObject(trabajo, 9, ref l, Marshal.SizeOf(typeof(Limites)))) { throw new Win32Exception(); }
    }

    [StructLayout(LayoutKind.Sequential)]
    struct Limites
    {
        public long PerProcessUserTimeLimit, PerJobUserTimeLimit;
        public uint LimitFlags;
        public UIntPtr MinimumWorkingSetSize, MaximumWorkingSetSize;
        public uint ActiveProcessLimit;
        public UIntPtr Affinity;
        public uint PriorityClass, SchedulingClass;
        public ulong ReadOps, WriteOps, OtherOps, ReadBytes, WriteBytes, OtherBytes;
        public UIntPtr ProcessMemoryLimit, JobMemoryLimit, PeakProcessMemoryUsed, PeakJobMemoryUsed;
    }

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern IntPtr CreateJobObject(IntPtr a, string n);
    [DllImport("kernel32.dll", SetLastError = true)]
    static extern bool SetInformationJobObject(IntPtr j, int clase, ref Limites l, int largo);
    [DllImport("kernel32.dll", SetLastError = true)]
    static extern bool AssignProcessToJobObject(IntPtr j, IntPtr p);
    [DllImport("kernel32.dll")]
    static extern bool CloseHandle(IntPtr h);
}

class VentanaAdmin : Form
{
    readonly TextBox correo = new TextBox(), clave = new TextBox(), otra = new TextBox();
    public string Correo { get { return correo.Text.Trim(); } }
    public string Clave { get { return clave.Text; } }

    public VentanaAdmin()
    {
        Text = "Signum SOL · Primer uso";
        Font = new Font("Segoe UI", 9.75f);
        AutoScaleMode = AutoScaleMode.Font;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = MinimizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        ClientSize = new Size(400, 330);
        TopMost = true;
        Controls.Add(new Label { Text = "Crea el usuario administrador de esta PC.\nEs para entrar a Signum SOL; no es tu Clave SOL.", Bounds = new Rectangle(24, 18, 352, 44) });
        Campo("Correo", correo, 72);
        Campo("Contraseña (mínimo 12 caracteres)", clave, 132);
        Campo("Repite la contraseña", otra, 192);
        clave.UseSystemPasswordChar = otra.UseSystemPasswordChar = true;
        Button ok = new Button { Text = "Crear y abrir", Bounds = new Rectangle(246, 272, 130, 34) };
        ok.Click += delegate
        {
            string error = Correo.IndexOf('@') < 1 ? "Escribe un correo válido."
                : Encoding.UTF8.GetByteCount(clave.Text) < 12 ? "La contraseña necesita al menos 12 caracteres."
                : clave.Text != otra.Text ? "Las contraseñas no coinciden." : null;
            if (error != null) { MessageBox.Show(this, error, Text, MessageBoxButtons.OK, MessageBoxIcon.Warning); return; }
            DialogResult = DialogResult.OK;
        };
        Controls.Add(ok);
        AcceptButton = ok;
    }

    void Campo(string titulo, TextBox caja, int y)
    {
        Controls.Add(new Label { Text = titulo, Bounds = new Rectangle(24, y, 352, 20) });
        caja.Bounds = new Rectangle(24, y + 22, 352, 26);
        Controls.Add(caja);
    }
}
