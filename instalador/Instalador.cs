using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("Instalador de Signum SOL")]
[assembly: AssemblyProduct("Signum SOL")]

// Al final de este exe van cuatro ZIP, sus tamaños (8 bytes cada uno) y la marca SIGNUMSOL1.
class Instalador : Form
{
    const string Marca = "SIGNUMSOL1";
    static string destino = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"Programs\SignumSOL");
    readonly ProgressBar barra = new ProgressBar();
    readonly Label texto = new Label();
    readonly Button boton = new Button();
    bool trabajando, terminado;

    [STAThread]
    static int Main(string[] args)
    {
        Application.EnableVisualStyles();
        // Prueba o instalación desatendida: /silencioso [/sinaccesos] [/carpeta=RUTA]
        bool silencioso = false, accesos = true;
        foreach (string a in args)
        {
            if (a == "/silencioso") { silencioso = true; }
            else if (a == "/sinaccesos") { accesos = false; }
            else if (a.StartsWith("/carpeta=")) { destino = a.Substring(9); }
        }
        destino = Comun.Carpeta(destino);
        if (!Environment.Is64BitOperatingSystem)
        {
            if (!silencioso) { MessageBox.Show("Signum SOL necesita Windows de 64 bits.", Comun.Nombre); }
            return 2;
        }
        if (silencioso)
        {
            try { Instalar(accesos, delegate { }); return 0; }
            catch (Exception e)
            {
                File.WriteAllText(Path.Combine(Path.GetTempPath(), "SignumSOL_instalador.log"), e.ToString());
                return 1;
            }
        }
        Application.Run(new Instalador());
        return 0;
    }

    Instalador()
    {
        bool existe = File.Exists(Path.Combine(destino, "version.txt"));
        Text = "Instalar Signum SOL";
        Font = new Font("Segoe UI", 9.75f);
        AutoScaleMode = AutoScaleMode.Font;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        ClientSize = new Size(440, 200);
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        texto.Bounds = new Rectangle(24, 20, 392, 84);
        texto.Text = existe
            ? "Signum SOL ya está instalado.\nSe actualizará y se conservarán los clientes y correos de esta PC."
            : "Se instalará Signum SOL para tu usuario de Windows.\nNecesita cerca de 1,5 GB libres. Los clientes y correos se guardarán solo en esta PC.";
        barra.Bounds = new Rectangle(24, 112, 392, 18);
        boton.Bounds = new Rectangle(296, 148, 120, 34);
        boton.Text = existe ? "Actualizar" : "Instalar";
        boton.Click += Pulsar;
        AcceptButton = boton;
        Controls.AddRange(new Control[] { texto, barra, boton });
        FormClosing += delegate(object s, FormClosingEventArgs e) { e.Cancel = trabajando; };
    }

    void Pulsar(object s, EventArgs e)
    {
        if (terminado)
        {
            Process.Start(Path.Combine(destino, Comun.Exe));
            Close();
            return;
        }
        trabajando = true;
        boton.Enabled = false;
        texto.Text = "Instalando. Puede tardar unos minutos.";
        Thread t = new Thread(delegate()
        {
            string error = null;
            try { Instalar(true, delegate(int p) { BeginInvoke((Action)delegate { barra.Value = p; }); }); }
            catch (Exception x) { error = x.Message; }
            BeginInvoke((Action)delegate
            {
                trabajando = false;
                boton.Enabled = true;
                terminado = error == null;
                texto.Text = terminado ? "Listo. Signum SOL quedó instalado.\nLo encontrarás en el escritorio y en el menú Inicio."
                    : "No se pudo instalar: " + error;
                boton.Text = terminado ? "Abrir" : "Reintentar";
            });
        });
        t.IsBackground = true;
        t.Start();
    }

    static void Instalar(bool accesos, Action<int> avance)
    {
        // No escribir en una carpeta ajena que ya tenga contenido.
        bool datosPrevios = File.Exists(Path.Combine(destino, @"web\database\signum.sqlite"));
        bool propia = File.Exists(Path.Combine(destino, "version.txt")) || datosPrevios
            || Directory.Exists(Path.Combine(destino, "_nuevo"));
        if (Directory.Exists(destino) && Directory.GetFileSystemEntries(destino).Length > 0 && !propia)
        {
            throw new IOException("La carpeta de destino ya contiene otros archivos.");
        }
        string nuevo = Path.Combine(destino, "_nuevo"), viejo = Path.Combine(destino, "_viejo");
        DriveInfo disco = new DriveInfo(Path.GetPathRoot(destino));
        if (disco.AvailableFreeSpace < 1500L * 1024 * 1024) { throw new IOException("Se necesitan 1,5 GB libres en el disco."); }

        Directory.CreateDirectory(destino);
        Recuperar(viejo);
        Comun.Borrar(nuevo);
        Directory.CreateDirectory(nuevo);
        Extraer(nuevo, avance);

        if (!Comun.Cerrar(destino)) { throw new IOException("Signum SOL sigue abierto. Ciérralo y vuelve a intentar."); }
        string db = Path.Combine(destino, @"web\database\signum.sqlite");
        if (File.Exists(db)) { File.Copy(db, db + ".anterior", true); }

        // Cambiar versión: si algo falla, se restaura la anterior.
        List<string> puestos = new List<string>();
        try
        {
            foreach (string r in Comun.Codigo)
            {
                string actual = Path.Combine(destino, r);
                if (File.Exists(actual) || Directory.Exists(actual)) { Comun.Mover(actual, Path.Combine(viejo, r)); }
                string origen = Path.Combine(nuevo, r);
                if (File.Exists(origen) || Directory.Exists(origen)) { Comun.Mover(origen, actual); puestos.Add(actual); }
            }
        }
        catch
        {
            foreach (string p in puestos) { Comun.Borrar(p); }
            Recuperar(viejo);
            throw;
        }
        // Marca de cambio completo; desde aquí _viejo ya no se restaura.
        if (Directory.Exists(viejo)) { File.WriteAllText(Path.Combine(viejo, "listo"), ""); }
        Comun.Borrar(nuevo);
        Comun.Borrar(viejo);
        if (accesos) { Registrar(); }
        avance(100);
    }

    // Devuelve a su sitio una versión que quedó apartada por un corte a mitad del cambio.
    static void Recuperar(string viejo)
    {
        if (!Directory.Exists(viejo)) { return; }
        if (!File.Exists(Path.Combine(viejo, "listo")))
        {
            foreach (string r in Comun.Codigo)
            {
                string v = Path.Combine(viejo, r);
                if (!File.Exists(v) && !Directory.Exists(v)) { continue; }
                string actual = Path.Combine(destino, r);
                Comun.Borrar(actual);
                Comun.Mover(v, actual);
            }
        }
        Comun.Borrar(viejo);
    }

    static void Extraer(string dir, Action<int> avance)
    {
        using (FileStream f = new FileStream(Application.ExecutablePath, FileMode.Open, FileAccess.Read, FileShare.Read))
        {
            const int Pie = 4 * 8 + 10;
            BinaryReader r = new BinaryReader(f);
            f.Seek(-Pie, SeekOrigin.End);
            long[] largos = { r.ReadInt64(), r.ReadInt64(), r.ReadInt64(), r.ReadInt64() };
            long suma = 0;
            bool valido = new string(r.ReadChars(10)) == Marca;
            foreach (long n in largos) { valido = valido && n > 0 && n < f.Length; suma += n; }
            if (!valido || suma > f.Length - Pie) { throw new InvalidDataException("El instalador está incompleto. Cópialo de nuevo."); }

            long inicio = f.Length - Pie - suma, hecho = 0;
            foreach (long largo in largos)
            {
                using (ZipArchive zip = new ZipArchive(new Tramo(f, inicio, largo), ZipArchiveMode.Read))
                {
                    ExtraerZip(zip, dir, delegate(int n) { hecho += n; avance((int)(hecho * 95 / Math.Max(hecho, TotalAprox))); });
                }
                inicio += largo;
            }
        }
    }

    // Solo para la barra de progreso.
    const long TotalAprox = 950L * 1024 * 1024;

    static void ExtraerZip(ZipArchive zip, string dir, Action<int> escrito)
    {
        byte[] buf = new byte[1 << 20];
        string baseDir = dir + "\\";
        foreach (ZipArchiveEntry e in zip.Entries)
        {
            string ruta = Path.GetFullPath(Path.Combine(dir, e.FullName));
            if (!ruta.StartsWith(baseDir, StringComparison.OrdinalIgnoreCase)) { throw new InvalidDataException("Paquete no válido."); }
            Directory.CreateDirectory(Path.GetDirectoryName(ruta));
            using (Stream s = e.Open())
            using (FileStream o = File.Create(ruta))
            {
                int n;
                while ((n = s.Read(buf, 0, buf.Length)) > 0) { o.Write(buf, 0, n); escrito(n); }
                if (o.Length != e.Length) { throw new InvalidDataException("El instalador está dañado. Cópialo de nuevo."); }
            }
        }
    }

    static void Registrar()
    {
        string exe = Path.Combine(destino, Comun.Exe);
        Type t = Type.GetTypeFromProgID("WScript.Shell");
        object shell = Activator.CreateInstance(t);
        foreach (Environment.SpecialFolder c in new[] { Environment.SpecialFolder.DesktopDirectory, Environment.SpecialFolder.Programs })
        {
            object l = t.InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, shell,
                new object[] { Path.Combine(Environment.GetFolderPath(c), Comun.Nombre + ".lnk") });
            l.GetType().InvokeMember("TargetPath", BindingFlags.SetProperty, null, l, new object[] { exe });
            l.GetType().InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, l, new object[] { destino });
            l.GetType().InvokeMember("Save", BindingFlags.InvokeMethod, null, l, null);
        }
        using (RegistryKey k = Registry.CurrentUser.CreateSubKey(Comun.ClaveDesinstalar))
        {
            k.SetValue("DisplayName", Comun.Nombre);
            k.SetValue("DisplayVersion", File.ReadAllText(Path.Combine(destino, "version.txt")).Trim());
            k.SetValue("DisplayIcon", exe);
            k.SetValue("InstallLocation", destino);
            k.SetValue("UninstallString", "\"" + exe + "\" /desinstalar");
            k.SetValue("NoModify", 1);
            k.SetValue("NoRepair", 1);
        }
    }
}

// Vista de solo lectura de una parte del archivo.
class Tramo : Stream
{
    readonly Stream s; readonly long ini, largo; long pos;
    public Tramo(Stream s, long ini, long largo) { this.s = s; this.ini = ini; this.largo = largo; }
    public override bool CanRead { get { return true; } }
    public override bool CanSeek { get { return true; } }
    public override bool CanWrite { get { return false; } }
    public override long Length { get { return largo; } }
    public override long Position { get { return pos; } set { pos = value; } }
    public override int Read(byte[] b, int o, int n)
    {
        n = (int)Math.Min(n, largo - pos);
        if (n <= 0) { return 0; }
        s.Position = ini + pos;
        n = s.Read(b, o, n);
        pos += n;
        return n;
    }
    public override long Seek(long d, SeekOrigin o)
    {
        pos = o == SeekOrigin.Begin ? d : o == SeekOrigin.Current ? pos + d : largo + d;
        return pos;
    }
    public override void Flush() { }
    public override void SetLength(long v) { throw new NotSupportedException(); }
    public override void Write(byte[] b, int o, int n) { throw new NotSupportedException(); }
}
