using System;
using System.Collections.Generic;
using System.IO;
using System.Threading;

// Compartido por el programa y el instalador.
static class Comun
{
    public const string Nombre = "Signum SOL";
    public const string Exe = "SignumSOL.exe";
    public const string ClaveDesinstalar = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\SignumSOL";

    // Únicas rutas que el instalador reemplaza y el desinstalador borra.
    // Los datos (web\.env, web\database\signum.sqlite, web\storage) nunca figuran aquí.
    public static readonly string[] Codigo = {
        "php", "python", ".venv", "navegadores", "src",
        @"web\app", @"web\bootstrap", @"web\config", @"web\public", @"web\resources", @"web\routes",
        @"web\vendor", @"web\database\migrations", @"web\database\seeders", @"web\database\factories",
        @"web\artisan", @"web\composer.json", @"web\composer.lock", @"web\.env.example",
        @"web\sunat_local.py", @"web\detalle.py", "LEEME.txt", "version.txt", Exe
    };

    public static string Carpeta(string dir)
    {
        return Path.GetFullPath(dir).TrimEnd('\\');
    }

    // Un identificador por carpeta permite probar sin tocar otra instalación.
    public static string Id(string dir)
    {
        uint h = 2166136261;
        foreach (char c in Carpeta(dir).ToLowerInvariant()) { h = (h ^ c) * 16777619; }
        return "SignumSOL_" + h.ToString("x8");
    }

    // Pide cerrar el programa instalado en esa carpeta y espera a que termine.
    public static bool Cerrar(string dir)
    {
        EventWaitHandle salir;
        if (EventWaitHandle.TryOpenExisting(@"Local\" + Id(dir) + "_salir", out salir))
        {
            using (salir) { salir.Set(); }
        }
        using (Mutex m = new Mutex(false, @"Local\" + Id(dir)))
        {
            bool libre;
            try { libre = m.WaitOne(30000); } catch (AbandonedMutexException) { libre = true; }
            if (libre) { m.ReleaseMutex(); }
            return libre;
        }
    }

    public static void Borrar(string ruta)
    {
        for (int i = 0; ; i++)
        {
            try
            {
                if (File.Exists(ruta)) { File.SetAttributes(ruta, FileAttributes.Normal); File.Delete(ruta); }
                else if (Directory.Exists(ruta)) { Directory.Delete(ruta, true); }
                return;
            }
            catch (Exception)
            {
                if (i == 20) { throw; }
                Thread.Sleep(250);
            }
        }
    }

    // El antivirus puede retener un archivo recién escrito; se reintenta unos segundos.
    public static void Mover(string de, string a)
    {
        for (int i = 0; ; i++)
        {
            try
            {
                Directory.CreateDirectory(Path.GetDirectoryName(a));
                if (Directory.Exists(de)) { Directory.Move(de, a); } else { File.Move(de, a); }
                return;
            }
            catch (Exception)
            {
                if (i == 40) { throw; }
                Thread.Sleep(250);
            }
        }
    }
}
