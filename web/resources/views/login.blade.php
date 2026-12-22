<!doctype html>
<html lang="es">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Ingresar · Signum SOL</title>
    <link rel="stylesheet" href="/signum.css?v=acceso">
</head>
<body class="login">
    <main class="login-shell">
        <div class="login-story">
            <div class="login-brand"><span class="login-mark" aria-hidden="true"></span>Signum SOL</div>
            <div class="login-story-copy">
                <h2>El buzón de tu estudio,<br>en un solo lugar.</h2>
                <p>Consulta las notificaciones y mensajes de tus clientes.</p>
            </div>
            <div class="login-illustration" aria-hidden="true">
                <div class="login-message login-message-back"></div>
                <div class="login-message login-message-front">
                    <span class="login-message-icon"><i class="login-mark"></i></span>
                    <span class="login-message-lines"><i></i><i></i><i></i></span>
                    <span class="login-message-dot"></span>
                </div>
            </div>
        </div>
        <div class="login-access">
            <div class="login-intro">
                <h1>Iniciar sesión</h1>
                <p>Ingresa con tu cuenta de Signum SOL.</p>
            </div>
            <form method="post" action="/ingresar">
                @csrf
                @if($errors->any())
                    <p id="login-error" class="login-error" role="alert">Revisa el correo y la contraseña.</p>
                @endif
                <label for="login-email">Correo electrónico</label>
                <input id="login-email" type="email" name="email" required autocomplete="username" spellcheck="false"
                    @if($errors->any()) aria-describedby="login-error" @endif>
                <label for="login-password">Contraseña</label>
                <input id="login-password" type="password" name="password" required autocomplete="current-password"
                    @if($errors->any()) aria-describedby="login-error" @endif>
                <button type="submit">Ingresar <span aria-hidden="true">→</span></button>
            </form>
        </div>
    </main>
</body>
</html>
