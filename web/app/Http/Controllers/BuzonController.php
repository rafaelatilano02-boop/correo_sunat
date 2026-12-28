<?php

namespace App\Http\Controllers;

use App\Models\ProgramacionDiaria;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;
use Illuminate\Database\Query\Builder;
use Illuminate\Database\UniqueConstraintViolationException;
use Illuminate\Support\Facades\Validator;
use Illuminate\Validation\Rule;

class BuzonController extends Controller
{
    public function sunafil(Request $request)
    {
        $clientes = $this->clientesBuzon($request)->addSelect('clientes.sunafil_habilitado')
            ->selectRaw("CASE WHEN usuario_sol <> '' AND clave_sol_enc <> '' THEN 1 ELSE 0 END AS sincronizable")
            ->orderBy('nombre')->orderBy('id')->get();
        $cliente = $request->has('cliente') ? $clientes->firstWhere('id', $request->integer('cliente')) : $clientes->first();
        abort_if(!$cliente && $request->has('cliente'), 404);
        $categorias = [
            'fiscalizacion'=>'Notificaciones de Fiscalización',
            'cobranza'=>'Notificaciones de Cobranza',
            'previas'=>'Acciones Previas',
            'formalizacion'=>'Formalización',
            'seguridad'=>'Seguridad y Salud en el Trabajo',
            'orientacion'=>'Sunafil te Orienta',
        ];
        $documentos = DB::table('documentos')->where('entidad', 'SUNAFIL')->where('cliente_id', $cliente?->id);
        $conteo = (clone $documentos)->selectRaw('COUNT(*) AS total');
        foreach (array_keys($categorias) as $clave) {
            $conteo->selectRaw("COUNT(CASE WHEN codigo LIKE ? THEN 1 END) AS {$clave}", [$clave.':%']);
        }
        $totalesCategorias = (array) $conteo->first();
        $total = $totalesCategorias['total'];
        unset($totalesCategorias['total']);
        $categoria = $request->query('categoria');
        if (!is_string($categoria) || !isset($categorias[$categoria])) {
            $categoria = array_key_first(array_filter($totalesCategorias)) ?? array_key_first($categorias);
        }
        $documentos->orderByDesc('fecha')->orderByDesc('id');
        $filas = (clone $documentos)->where('codigo', 'like', $categoria.':%')->paginate(25)
            ->appends(['cliente'=>$cliente?->id, 'categoria'=>$categoria]);
        $historicas = null;
        if ($total > array_sum($totalesCategorias)) {
            foreach (array_keys($categorias) as $clave) {
                $documentos->where('codigo', 'not like', $clave.':%');
            }
            $historicas = $documentos->paginate(25, ['*'], 'historicas')
                ->appends(['cliente'=>$cliente?->id, 'categoria'=>$categoria]);
        }
        $revision = DB::table('revisiones')->where('entidad', 'SUNAFIL')->where('cliente_id', $cliente?->id)->latest('id')->first();
        $archivosSunafil = DB::table('documento_archivos')->whereIn('documento_id', $filas->pluck('id'))
            ->orderBy('id')->get(['id','documento_id','nombre'])->groupBy('documento_id');

        $totales = $this->totalesBandejas($cliente?->id);
        return response()->view('buzon', ['bandeja'=>'sunafil','alta'=>false,'config'=>false,
            'clientes'=>$clientes,'cliente'=>$cliente,'totales'=>$totales,
            'categorias'=>$categorias,'categoria'=>$categoria,'totalesCategorias'=>$totalesCategorias,'historicas'=>$historicas,
            'filas'=>$filas,'revision'=>$revision,'archivosSunafil'=>$archivosSunafil,'sunafil'=>SunatController::sunafilHabilitado()])
            ->header('Cache-Control', 'private, no-store');
    }

    public function autorizarSunafil(Request $request, int $id)
    {
        abort_unless($request->user()->admin, 403);
        $request->validate(['habilitado'=>'required|boolean']);
        $habilitado = $request->boolean('habilitado');
        DB::transaction(function () use ($request, $id, $habilitado): void {
            $cliente = DB::table('clientes')->where('id', $id)->whereNull('archivado_at');
            $actual = (clone $cliente)->lockForUpdate()->first(['sunafil_habilitado']);
            abort_unless($actual, 404);
            if ((bool) $actual->sunafil_habilitado !== $habilitado) {
                $cliente->update(['sunafil_habilitado'=>$habilitado]);
                $this->registrarCambio($request, $id, $habilitado ? 'SUNAFIL habilitado' : 'SUNAFIL deshabilitado');
            }
        });

        return redirect()->route('clientes.editar', ['cliente'=>$id])->with('estado', 'Permiso de SUNAFIL actualizado.');
    }

    public function automatizacion(Request $request)
    {
        abort_unless($request->user()->admin, 403);
        $entidad = $request->query('entidad') === 'SUNAFIL' ? 'SUNAFIL' : 'SUNAT';
        $ultimas = DB::table('revisiones')->where('entidad', $entidad)->where('origen', 'automatica')
            ->selectRaw('cliente_id, MAX(id) as revision_id')->groupBy('cliente_id');
        $clientes = $this->clientes($request)
            ->leftJoinSub($ultimas, 'ultimas', 'ultimas.cliente_id', '=', 'clientes.id')
            ->leftJoin('revisiones as r', 'r.id', '=', 'ultimas.revision_id')
            ->select('clientes.id', 'clientes.nombre', 'clientes.ruc', 'clientes.intervalo_minutos', 'clientes.sunafil_habilitado',
                'r.fecha', 'r.estado', 'r.nuevas', 'r.motivo')
            ->selectRaw("CASE WHEN clientes.usuario_sol <> '' AND clientes.clave_sol_enc <> '' THEN 1 ELSE 0 END AS sincronizable")
            ->orderBy('clientes.nombre')->orderBy('clientes.id')->get();
        $horaDiaria = Schema::hasTable('programacion_diaria') ? ProgramacionDiaria::para($entidad)->value('hora') : null;

        return response()->view('hub', ['tipo'=>'automatizacion', 'clientes'=>$clientes, 'horaDiaria'=>$horaDiaria,
            'entidad'=>$entidad])
            ->header('Cache-Control', 'private, no-store');
    }

    public function resumen(Request $request)
    {
        $permitidos = $this->clientes($request)->select('clientes.id');
        $base = DB::table('documentos')->where('entidad', 'SUNAT')->whereIn('cliente_id', $permitidos);
        $clientes = $this->clientes($request)->select('clientes.id','clientes.nombre','clientes.ruc')
            ->selectSub((clone $base)->selectRaw('count(*)')->whereColumn('cliente_id','clientes.id')
                ->whereNull('leido_at'), 'pendientes')
            ->orderByDesc('pendientes')->orderBy('nombre')->get();
        $pendientes = (clone $base)->whereNull('leido_at')->count();
        $recientes = DB::table('revisiones as r')->join('clientes as c','c.id','=','r.cliente_id')
            ->where('r.entidad', 'SUNAT')->whereIn('r.cliente_id',$permitidos)->whereIn('r.estado',['error','parcial'])
            ->orderByDesc('r.id')->limit(20)->get(['r.cliente_id','c.nombre','r.fecha','r.estado','r.motivo','r.nuevas']);
        return response()->view('hub', ['tipo'=>'panel','clientes'=>$clientes,'pendientes'=>$pendientes,'recientes'=>$recientes])
            ->header('Cache-Control', 'private, no-store');
    }

    public function unificado(Request $request)
    {
        $datos=$request->validate(['q'=>'nullable|string|max:150','filtro'=>'nullable|in:todos,pendientes,adjuntos',
            'bandeja'=>'nullable|in:todos,mensajes,notificaciones']);
        $permitidos=$this->clientes($request)->select('clientes.id');
        $filas=DB::table('documentos')->join('clientes','clientes.id','=','documentos.cliente_id')
            ->where('documentos.entidad', 'SUNAT')->whereIn('documentos.cliente_id',$permitidos)
            ->leftJoin('users','users.id','=','documentos.lector_id')
            ->select('documentos.*','clientes.nombre as cliente_nombre','clientes.ruc as cliente_ruc','users.name as lector')
            ->when($request->filled('q'),fn($q)=>$q->where(function($w)use($request){
                $w->where('documentos.asunto','like','%'.$request->query('q').'%')
                    ->orWhere('clientes.nombre','like','%'.$request->query('q').'%')
                    ->orWhere('clientes.ruc','like','%'.$request->query('q').'%');
            }))
            ->when($request->query('filtro')==='pendientes',fn($q)=>$q->whereNull('documentos.leido_at'))
            ->when($request->query('filtro')==='adjuntos',fn($q)=>$q->where('documentos.adjunto',true))
            ->when(in_array($request->query('bandeja'),['mensajes','notificaciones'],true),fn($q)=>$q->where('documentos.bandeja',$request->query('bandeja')))
            ->orderByDesc('documentos.fecha')
            ->orderByDesc('documentos.id')->paginate(30)->withQueryString();
        return response()->view('hub',['tipo'=>'todos','filas'=>$filas,'pendientes'=>(clone $filas)->total()])
            ->header('Cache-Control', 'private, no-store');
    }

    private function clientes(Request $request): Builder
    {
        $user = $request->user();
        return DB::table('clientes')->whereNull('archivado_at')->when(!$user->admin, fn ($q) =>
            $q->whereIn('id', DB::table('asignaciones')->select('cliente_id')->where('user_id', $user->id))
        );
    }

    public function directorio(Request $request)
    {
        $request->validate(['q'=>'nullable|string|max:150']);
        $sunat = $request->user()->admin && SunatController::habilitado();
        $clientes = $this->clientes($request)->select('clientes.id', 'clientes.nombre', 'clientes.ruc')
            ->selectSub(DB::table('documentos')->where('entidad', 'SUNAT')->selectRaw('count(*)')->whereColumn('cliente_id', 'clientes.id')
                ->whereNull('leido_at'), 'pendientes')
            ->selectRaw("CASE WHEN usuario_sol <> '' AND clave_sol_enc <> '' THEN 1 ELSE 0 END AS sincronizable")
            ->when($request->filled('q'), function ($consulta) use ($request) {
                $texto = '%'.$request->query('q').'%';
                $consulta->where(fn ($q) => $q->where('nombre', 'like', $texto)->orWhere('ruc', 'like', $texto));
            })->orderBy('nombre')->orderBy('id')->get();
        $visor = $sunat && SunatController::visorDisponible();

        return response()->view('hub', ['tipo'=>'clientes','clientes'=>$clientes,'sunat'=>$sunat,'visor'=>$visor])
            ->header('Cache-Control', 'private, no-store');
    }

    public function plantilla(Request $request)
    {
        abort_unless($request->user()->admin, 403);
        return response("\xEF\xBB\xBFruc;razon_social;usuario_sol;clave_sol\r\n", 200, [
            'Content-Type'=>'text/csv; charset=UTF-8',
            'Content-Disposition'=>'attachment; filename="signum-clientes.csv"',
            'Cache-Control'=>'private, no-store',
        ]);
    }

    public function importarClientes(Request $request)
    {
        abort_unless($request->user()->admin, 403);
        $request->validate(['archivo'=>'required|file|max:512|extensions:csv']);
        $real = SunatController::habilitado();
        $volver = redirect()->route('clientes.lista');
        $archivo = fopen($request->file('archivo')->getPathname(), 'r');
        if ($archivo === false) {
            return $volver->withErrors(['archivo'=>'No se pudo leer el archivo.']);
        }
        $filas = [];
        try {
            $cabecera = preg_replace('/^\xEF\xBB\xBF/', '', fgets($archivo) ?: '');
            $separador = str_contains($cabecera, ';') ? ';' : ',';
            if (str_getcsv(rtrim($cabecera, "\r\n"), $separador, '"', '') !== ['ruc','razon_social','usuario_sol','clave_sol']) {
                return $volver->withErrors(['archivo'=>'Usa la plantilla CSV y conserva los encabezados.']);
            }
            $numero = 1;
            while (($celdas = fgetcsv($archivo, 0, $separador, '"', '')) !== false) {
                $numero++;
                if ($celdas === [null]) {
                    continue;
                }
                if (count($filas) >= 500) {
                    return $volver->withErrors(['archivo'=>'Puedes importar hasta 500 clientes por archivo.']);
                }
                if (count($celdas) !== 4 || !mb_check_encoding($celdas, 'UTF-8')) {
                    return $volver->withErrors(['archivo'=>"Registro CSV {$numero}: revisa las cuatro columnas y guarda como CSV UTF-8."]);
                }
                [$ruc, $nombre, $usuario, $clave] = $celdas;
                $datos = ['ruc'=>trim($ruc), 'nombre'=>trim($nombre), 'usuario'=>trim($usuario), 'password'=>$clave];
                $validacion = Validator::make($datos, [
                    'ruc'=>['required','regex:/^[0-9]{11}$/'], 'nombre'=>'max:200',
                    'usuario'=>$real ? 'required|string|max:60' : 'prohibited',
                    'password'=>$real ? 'required|string|max:256' : 'prohibited',
                ]);
                if ($validacion->fails()) {
                    return $volver->withErrors(['archivo'=>"Registro CSV {$numero}: revisa el RUC, la razón social y los campos SOL."]);
                }
                if (isset($filas[$datos['ruc']])) {
                    return $volver->withErrors(['archivo'=>"Registro CSV {$numero}: el RUC está repetido en el archivo."]);
                }
                $filas[$datos['ruc']] = $datos;
            }
        } finally {
            fclose($archivo);
        }
        if (!$filas) {
            return $volver->withErrors(['archivo'=>'La plantilla no contiene clientes.']);
        }
        try {
            DB::transaction(function () use ($request, $real, $filas) {
                foreach ($filas as $datos) {
                    $this->crearCliente($request, $datos, $real);
                }
            });
        } catch (UniqueConstraintViolationException) {
            return $volver->withErrors(['archivo'=>'Uno de los RUC del archivo ya está registrado. Revisa también los clientes archivados.']);
        }
        return $volver->with('estado', count($filas).' clientes importados.');
    }

    private function documento(Request $request, int $id, string $entidad = 'SUNAT'): object
    {
        $doc = DB::table('documentos')->where('entidad', $entidad)
            ->whereIn('cliente_id', $this->clientes($request)->select('id'))->find($id);
        abort_unless($doc, 404);
        return $doc;
    }

    public function detalle(Request $request, int $id)
    {
        $doc = $this->documento($request, $id);
        // Abrir registra la primera lectura compartida y la primera apertura de cada usuario.
        DB::transaction(function () use ($request, $id) {
            $ahora = now('UTC');
            DB::table('documentos')->where('id', $id)->whereNull('leido_at')->update([
                'lector_id'=>$request->user()->id, 'leido_at'=>$ahora,
            ]);
            DB::table('documento_lecturas')->insertOrIgnore([
                'documento_id'=>$id, 'user_id'=>$request->user()->id, 'abierto_at'=>$ahora,
            ]);
        });
        $doc = $this->documento($request, $id);
        $primerLector = $doc->lector_id ? DB::table('users')->where('id', $doc->lector_id)->value('name') : null;
        $lectores = DB::table('documento_lecturas as l')->join('users as u', 'u.id', '=', 'l.user_id')
            ->where('l.documento_id', $id)->orderBy('l.abierto_at')->orderBy('l.user_id')
            ->get(['u.name', 'l.abierto_at']);
        $cliente = $this->clientes($request)->where('id', $doc->cliente_id)->value('nombre');
        $detalle = DB::table('documento_detalles')->where('documento_id', $id)->first();
        $archivos = DB::table('documento_archivos')->where('documento_id', $id)->orderBy('id')->get(['id','nombre','bytes','origen','sha256']);
        $parrafos = [];
        $enlazados = [];
        if ($detalle) {
            $porHash = $archivos->keyBy('sha256');
            $enlaces = json_decode($detalle->enlaces ?? '[]', true) ?: [];
            $bloques = preg_split('/\n(?:[\r\h\x{200B}\x{FEFF}]*\n)+/u', $detalle->cuerpo, -1,
                PREG_SPLIT_NO_EMPTY | PREG_SPLIT_OFFSET_CAPTURE);
            foreach ($bloques as [$texto, $inicio]) {
                $partes = [];
                $cursor = 0;
                foreach ($enlaces as [$pos, $largo, $hash]) {
                    $offset = $pos - $inicio;
                    $archivo = $porHash->get($hash);
                    if (!$archivo || $offset < $cursor || $largo <= 0 || $offset + $largo > strlen($texto)) {
                        continue;
                    }
                    $partes[] = [substr($texto, $cursor, $offset - $cursor), null];
                    $partes[] = [substr($texto, $offset, $largo), $archivo->id];
                    $enlazados[$archivo->id] = true;
                    $cursor = $offset + $largo;
                }
                $partes[] = [substr($texto, $cursor), null];
                $parrafos[] = array_map(static fn ($parte) => [
                    preg_replace('/[\h\x{200B}\x{FEFF}]+/u', ' ', $parte[0]), $parte[1]
                ], $partes);
            }
        }
        $importar = $request->user()->admin && SunatController::habilitado();
        return response()->view('detalle', compact('doc','cliente','detalle','archivos','importar','parrafos','enlazados','lectores','primerLector'))
            ->header('Cache-Control','private, no-store');
    }

    public function archivo(Request $request, int $id, int $archivo)
    {
        $this->documento($request, $id);
        return $this->descargarArchivo($request, $id, $archivo);
    }

    public function archivoSunafil(Request $request, int $id, int $archivo)
    {
        $this->documento($request, $id, 'SUNAFIL');
        return $this->descargarArchivo($request, $id, $archivo);
    }

    private function descargarArchivo(Request $request, int $id, int $archivo)
    {
        $file = DB::table('documento_archivos')->where('documento_id', $id)->find($archivo);
        abort_unless($file, 404);
        $bytes = base64_decode($file->contenido, true);
        abort_unless($bytes !== false && hash_equals($file->sha256, hash('sha256', $bytes)), 409);
        $pdf = str_starts_with($bytes, '%PDF-') && str_ends_with(strtolower($file->nombre), '.pdf');
        $txt = str_ends_with(strtolower($file->nombre), '.txt') && !str_contains($bytes, "\0");
        $inline = ($pdf || $txt) && $request->boolean('ver');
        $type = $pdf ? 'application/pdf' : ($txt ? 'text/plain; charset=utf-8' : 'application/octet-stream');
        $response = response($bytes, 200, ['Content-Type'=>$type,
            'Cache-Control'=>'private, no-store', 'X-Content-Type-Options'=>'nosniff']);
        $fallback = preg_replace('/[^\x20-\x7e]|%/', '_', $file->nombre);
        $response->headers->set('Content-Disposition', $response->headers->makeDisposition(
            $inline ? 'inline' : 'attachment', $file->nombre, $fallback));
        return $response;
    }

    private function clientesBuzon(Request $request): Builder
    {
        return $this->clientes($request)->select('clientes.id','clientes.ruc','clientes.nombre','clientes.intervalo_minutos')
            ->selectSub(DB::table('documentos')->where('entidad', 'SUNAT')->selectRaw('count(*)')
                ->whereColumn('cliente_id', 'clientes.id')->whereNull('leido_at'), 'pendientes');
    }

    private function totalesBandejas(?int $clienteId)
    {
        return DB::table('documentos')->where('entidad', 'SUNAT')->where('cliente_id', $clienteId)
            ->whereNull('leido_at')->groupBy('bandeja')->selectRaw('bandeja, count(*) as n')->pluck('n', 'bandeja');
    }

    public function index(Request $request)
    {
        $editar = $request->routeIs('clientes.editar');
        $alta = $editar || $request->routeIs('clientes.nuevo');
        $config = $request->routeIs('configuracion');
        abort_if(($config || $alta) && !$request->user()->admin, 403);
        $horarioDisponible = Schema::hasTable('programacion_diaria');
        $horarioDiario = $horarioDisponible ? ProgramacionDiaria::para('SUNAT')->first() : null;
        $horarioSunafil = $config && $horarioDisponible ? ProgramacionDiaria::para('SUNAFIL')->first() : null;
        $archivados = $config ? DB::table('clientes')->whereNotNull('archivado_at')
            ->orderByDesc('archivado_at')->get() : [];
        $trabajadores = ($alta || $config) ? DB::table('users')->where('admin', 0)->whereNull('retirado_at')
            ->when(!$config, fn ($q) => $q->where('activo', true))
            ->orderBy('name')->get($config ? ['id','name','email','activo'] : ['id','name']) : [];
        $historial = $config ? DB::table('cambios_cliente as h')
            ->join('users as u', 'u.id', '=', 'h.user_id')->join('clientes as c', 'c.id', '=', 'h.cliente_id')
            ->latest('h.id')->limit(20)->get(['u.name','c.nombre','h.fecha','h.campos']) : [];
        $request->validate(['q'=>'nullable|string|max:150', 'filtro'=>'nullable|in:todos,pendientes,adjuntos',
            'etiqueta'=>'nullable|string|max:150']);
        $sunat = SunatController::habilitado();
        $clientes = $this->clientesBuzon($request)
            ->when($editar, fn ($q) => $q->addSelect('clientes.sunafil_habilitado')
                ->selectRaw("CASE WHEN TRIM(usuario_sol) <> '' THEN 1 ELSE 0 END AS usuario_sol_registrado")
                ->selectRaw("CASE WHEN TRIM(clave_sol_enc) <> '' THEN 1 ELSE 0 END AS clave_sol_registrada"))
            ->when($sunat && $request->user()->admin, fn ($q) =>
            $q->selectRaw("CASE WHEN usuario_sol <> '' AND clave_sol_enc <> '' THEN 1 ELSE 0 END AS sincronizable")
        )->orderBy('nombre')->get();
        $cliente = $request->has('cliente') ? $clientes->firstWhere('id', $request->integer('cliente')) : $clientes->first();
        abort_if(!$cliente && $request->has('cliente'), 404);
        if ($editar) {
            abort_unless($request->has('cliente') && $cliente, 404);
            $cliente->equipo = DB::table('asignaciones')->where('cliente_id', $cliente->id)->pluck('user_id')->all();
            $cliente->cambios = DB::table('cambios_cliente')->join('users', 'users.id', '=', 'user_id')
                ->where('cliente_id', $cliente->id)->latest('cambios_cliente.id')->limit(10)->get(['name','fecha','campos']);
        }
        $bandeja = $request->query('bandeja', 'notificaciones');
        abort_unless(in_array($bandeja, ['notificaciones', 'mensajes'], true), 404);
        $base = DB::table('documentos')->where('entidad', 'SUNAT')->where('cliente_id', $cliente?->id);
        $revision = $sunat && $cliente ? DB::table('revisiones')->where('entidad', 'SUNAT')->where('cliente_id', $cliente->id)->latest('id')->first() : null;
        $contenidoPendiente = collect();
        if ($cliente && $sunat) {
            $idsPendientes = DB::table('documentos as d')
                ->leftJoin('documento_detalles as t', 't.documento_id', '=', 'd.id')
                ->where('d.cliente_id', $cliente->id)->where('d.entidad', 'SUNAT')->where('d.bandeja', $bandeja)
                ->where(function ($q) {
                    $q->whereNull('t.documento_id')->orWhere('t.incompleto', true)
                        ->orWhereNull('t.cuerpo')->orWhere('t.cuerpo', '')
                        ->orWhere('t.enlaces_revisados', false)
                        ->orWhere(fn ($links) => $links->whereNull('t.enlaces')->whereExists(fn ($files) => $files
                            ->selectRaw('1')->from('documento_archivos as a')
                            ->whereColumn('a.documento_id', 'd.id')->where('a.origen', 'enlace')))
                        ->orWhere(fn ($adjunto) => $adjunto->where('d.adjunto', true)->whereNotExists(fn ($files) => $files
                            ->selectRaw('1')->from('documento_archivos as a')->whereColumn('a.documento_id', 'd.id')));
                })
                ->orderByDesc('d.fecha')->orderByDesc('d.id')->pluck('d.id');
            $contenidoPendiente = $idsPendientes->values()->mapWithKeys(
                fn ($id, $index) => [$id => $index + 1]
            );
        }
        $totales = $this->totalesBandejas($cliente?->id);
        $base->where('bandeja', $bandeja);
        $hasta = (clone $base)->max('id') ?? 0;
        $etiquetas = DB::table('documento_etiquetas')
            ->whereIn('documento_id', (clone $base)->select('id'))
            ->selectRaw('nombre, MIN(color) as color')->groupBy('nombre')->orderBy('nombre')->get();
        foreach ($etiquetas as $tag) {
            if (!preg_match('/^#[a-f0-9]{6}$/iD', $tag->color)) {
                $tag->color = '#64748b';
            }
            // Contraste del texto sobre el fondo original de SOL.
            [$r,$g,$b] = array_map(static function ($hex) {
                $v = hexdec($hex) / 255;
                return $v <= 0.04045 ? $v / 12.92 : (($v + 0.055) / 1.055) ** 2.4;
            }, str_split(substr($tag->color, 1), 2));
            $tag->texto = 0.2126*$r + 0.7152*$g + 0.0722*$b > 0.179 ? '#000' : '#fff';
        }
        $filas = $base->leftJoin('users', 'lector_id', '=', 'users.id')
            ->select('documentos.*', 'users.name as lector')
            ->when($request->filled('etiqueta'), fn ($q) => $q->whereIn('documentos.id',
                DB::table('documento_etiquetas')->select('documento_id')->where('nombre', $request->query('etiqueta'))))
            ->when($request->filled('q'), function ($query) use ($request) {
                $term = $request->query('q');
                $query->where(function ($q) use ($term) {
                    $q->where('asunto', 'like', '%'.$term.'%');
                    if (preg_match('~^(\d{2})/(\d{2})/(\d{4})$~', $term, $m)) {
                        $q->orWhereDate('fecha', "$m[3]-$m[2]-$m[1]");
                    }
                });
            })
            ->when($request->filtro === 'pendientes', fn ($q) => $q->whereNull('leido_at'))
            ->when($request->filtro === 'adjuntos', fn ($q) => $q->where('adjunto', true))
            ->orderByDesc('fecha')->orderByDesc('documentos.id')->paginate(25)->withQueryString();
        $filas->getCollection()->transform(function ($fila) use ($contenidoPendiente) {
            $fila->contenido_pendiente_numero = $contenidoPendiente->get($fila->id);
            return $fila;
        });
        $porDocumento = DB::table('documento_etiquetas')->whereIn('documento_id', $filas->pluck('id'))
            ->orderBy('nombre')->get()->groupBy('documento_id');
        $totalContenidoPendiente = $contenidoPendiente->count();
        return response()->view('buzon', compact('clientes', 'cliente', 'bandeja', 'totales', 'filas', 'alta', 'trabajadores', 'config', 'archivados', 'sunat', 'revision', 'etiquetas', 'porDocumento', 'hasta', 'historial', 'totalContenidoPendiente', 'horarioDisponible', 'horarioDiario', 'horarioSunafil'))
            ->header('Cache-Control', 'private, no-store');
    }

    private function registrarCambio(Request $request, int $id, string $campos): void
    {
        DB::table('cambios_cliente')->insert(['cliente_id'=>$id,'user_id'=>$request->user()->id,
            'campos'=>$campos,'fecha'=>now()]);
    }

    public function archivar(Request $request, int $id)
    {
        abort_unless($request->user()->admin, 403);
        DB::transaction(function () use ($request, $id) {
            abort_unless(DB::table('clientes')->where('id', $id)->whereNull('archivado_at')->update([
                'archivado_at'=>now(), 'archivado_por'=>$request->user()->id,
            ]), 404);
            $this->registrarCambio($request, $id, 'Cliente archivado');
        });
        return redirect('/configuracion')->with('estado', 'Cliente eliminado de la lista activa. Puedes restaurarlo aquí.');
    }

    public function restaurar(Request $request, int $id)
    {
        abort_unless($request->user()->admin, 403);
        DB::transaction(function () use ($request, $id) {
            abort_unless(DB::table('clientes')->where('id', $id)->whereNotNull('archivado_at')->update([
                'archivado_at'=>null, 'archivado_por'=>null,
            ]), 404);
            $this->registrarCambio($request, $id, 'Cliente restaurado');
        });
        return redirect('/?cliente='.$id)->with('estado', 'Cliente restaurado con sus asignaciones anteriores.');
    }

    public function guardar(Request $request)
    {
        abort_unless($request->user()->admin, 403);
        $real = SunatController::habilitado();
        $datos = $request->validate([
            'usuario'=> $real ? 'required|string|max:60' : 'prohibited',
            'password'=> $real ? 'required|string|max:256' : 'prohibited',
            'ruc'=>['required','string','regex:/^[0-9]{11}$/','unique:clientes,ruc'],
            'nombre'=>'nullable|string|max:200',
            'intervalo_minutos'=>'sometimes|required|integer|in:0,15,30,60',
            'trabajador'=>['nullable','integer', Rule::exists('users','id')->where('admin', 0)->where('activo', true)],
        ], [
            'ruc.unique'=>'Ya registraste este RUC. Si lo eliminaste, restáuralo en Configuración.',
            'ruc'=>'El RUC debe tener 11 dígitos.',
            'nombre'=>'La razón social admite hasta 200 caracteres.',
            'trabajador'=>'Selecciona un trabajador válido.',
        ]);
        $id = DB::transaction(fn () => $this->crearCliente($request, $datos, $real));
        return redirect('/?cliente='.$id)->with('estado', 'Cliente registrado.');
    }

    private function crearCliente(Request $request, array $datos, bool $real): int
    {
        $id = DB::table('clientes')->insertGetId([
            'intervalo_minutos'=>$datos['intervalo_minutos'] ?? 0,
            'ruc'=>$datos['ruc'], 'nombre'=>($datos['nombre'] ?? '') !== '' ? $datos['nombre'] : 'Sin razón social',
            'usuario_sol'=>$real ? $datos['usuario'] : null,
            'clave_sol_enc'=>$real ? SunatController::cifrar($datos['password'], $datos['ruc']) : null,
        ]);
        if (isset($datos['trabajador'])) {
            DB::table('asignaciones')->insert(['cliente_id'=>$id, 'user_id'=>$datos['trabajador']]);
        }
        $this->registrarCambio($request, $id, 'Cliente registrado');
        return $id;
    }

    public function actualizar(Request $request, int $id)
    {
        abort_unless($request->user()->admin, 403);
        $sol = SunatController::habilitado();
        $datos = $request->validate([
            'ruc'=>'prohibited', 'nombre'=>'required|string|max:200',
            'intervalo_minutos'=>'sometimes|required|integer|in:0,15,30,60',
            'usuario'=>$sol ? 'nullable|required_with:password|string|max:60' : 'prohibited',
            'password'=>$sol ? 'nullable|required_with:usuario|string|max:256' : 'prohibited',
            'equipo'=>'sometimes|array|prohibited_if:retirar,1',
            'retirar'=>'sometimes|in:1',
            'equipo.*'=>['integer','distinct',Rule::exists('users','id')->where('admin', 0)->where('activo', true)],
        ], [
            'usuario.required_with'=>'Ingresa también el usuario SOL.',
            'password.required_with'=>'Ingresa también la nueva clave SOL.',
            'equipo.*.exists'=>'Selecciona un trabajador válido.',
            'equipo.prohibited_if'=>'Desmarca los trabajadores antes de retirar todos los accesos.',
        ]);
        $modificado = DB::transaction(function () use ($request, $datos, $id) {
            $query = DB::table('clientes')->where('id', $id)->whereNull('archivado_at');
            $cliente = (clone $query)->lockForUpdate()->first(['ruc','nombre','intervalo_minutos']);
            abort_unless($cliente, 404);
            $campos = $valores = [];
            if (isset($datos['intervalo_minutos']) && (int)$datos['intervalo_minutos'] !== (int)$cliente->intervalo_minutos) {
                $valores['intervalo_minutos'] = $datos['intervalo_minutos'];
                $campos[] = 'Frecuencia de sincronización';
            }
            if ($datos['nombre'] !== $cliente->nombre) {
                $valores['nombre'] = $datos['nombre'];
                $campos[] = 'Razón social';
            }
            if (isset($datos['password'])) {
                $valores['usuario_sol'] = $datos['usuario'];
                $valores['clave_sol_enc'] = SunatController::cifrar($datos['password'], $cliente->ruc);
                $campos[] = 'Credenciales SOL';
            }
            if ($valores) {
                $query->update($valores);
            }
            if (isset($datos['equipo']) || isset($datos['retirar'])) {
                $asignaciones = DB::table('asignaciones')->where('cliente_id', $id);
                $actual = $asignaciones->pluck('user_id')->all();
                $nuevo = $datos['equipo'] ?? [];
                if (array_diff($actual, $nuevo) || array_diff($nuevo, $actual)) {
                    $asignaciones->whereNotIn('user_id', $nuevo)->delete();
                    foreach (array_diff($nuevo, $actual) as $user) {
                        DB::table('asignaciones')->insert(['cliente_id'=>$id,'user_id'=>$user]);
                    }
                    $campos[] = 'Asignaciones';
                }
            }
            if (!$campos) {
                return false;
            }
            $this->registrarCambio($request, $id, implode(', ', $campos));
            return true;
        });
        return redirect('/?cliente='.$id)->with('estado', $modificado ? 'Cliente actualizado.' : 'Sin cambios.');
    }

    public function leerTodos(Request $request, int $id)
    {
        $datos = $request->validate(['bandeja'=>'required|in:mensajes,notificaciones', 'hasta'=>'required|integer|min:1']);
        abort_unless($this->clientes($request)->where('clientes.id', $id)->exists(), 404);
        $cantidad = DB::table('documentos')->where('entidad', 'SUNAT')->where('cliente_id', $id)
            ->where('bandeja', $datos['bandeja'])->where('id', '<=', $datos['hasta'])
            ->whereNull('leido_at')->update(['lector_id'=>$request->user()->id, 'leido_at'=>now()]);
        return back()->with('estado', "Documentos marcados como leídos en el equipo: ".$cantidad);
    }

    public function leer(Request $request, int $id)
    {
        $doc = DB::table('documentos')->where('entidad', 'SUNAT')->where('id', $id)
            ->whereIn('cliente_id', $this->clientes($request)->select('id'));
        abort_unless($doc->exists(), 404);
        // Solo la primera lectura registrada puede cambiar el documento.
        $doc->whereNull('leido_at')->update(['lector_id'=>$request->user()->id, 'leido_at'=>now()]);
        return back();
    }
}
