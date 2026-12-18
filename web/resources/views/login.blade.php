<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ingresar · Signum SOL</title><link rel="stylesheet" href="/signum.css">
<body class="login"><form class="box" method="post" action="/ingresar">@csrf
<strong class="logo">✉ &nbsp; Signum SOL</strong>
<h1>Iniciar sesión</h1><p>Accede al buzón del estudio.</p>
@if($errors->any()) <p role="alert">Revisa el correo y la contraseña.</p> @endif
<label>Correo electrónico<input type="email" name="email" required autocomplete="username"></label>
<label>Contraseña<input type="password" name="password" required autocomplete="current-password"></label>
<button>Ingresar</button></form></body></html>
