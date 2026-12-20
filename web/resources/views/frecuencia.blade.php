<label>Frecuencia de sincronización
<select name="intervalo_minutos">
@foreach([0=>'Solo manual',15=>'Cada 15 minutos',30=>'Cada 30 minutos',60=>'Cada hora'] as $minutos=>$texto)
<option value="{{ $minutos }}" @selected((string)old('intervalo_minutos',$intervalo)===(string)$minutos)>{{ $texto }}</option>
@endforeach
</select></label>
<p>Siempre puedes sincronizar a mano, incluso en grupo.
@if($horarioDiario) El horario diario común está activo y sustituye esta frecuencia mientras permanezca habilitado.@endif
@if(!config('signum.automatico')) La programación está desactivada en este equipo. La frecuencia queda guardada para el VPS.@endif</p>
