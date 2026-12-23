<?php

return [
    'sunat' => env('SIGNUM_SUNAT_LOCAL', false),
    'sunafil' => env('SIGNUM_SUNAFIL', false) === true,
    'mariadb' => env('SIGNUM_WEB_MARIADB', false) === true,
    'visor_web' => env('SIGNUM_VISOR_WEB', false) === true,
    'automatico' => PHP_OS_FAMILY === 'Linux' && env('SIGNUM_VPS_SYNC', false) === true,
    'admin' => (int) env('SIGNUM_VPS_ADMIN_ID', 0),
];
