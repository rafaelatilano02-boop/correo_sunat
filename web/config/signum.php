<?php

return [
    'sunat' => env('SIGNUM_SUNAT_LOCAL', false),
    'automatico' => PHP_OS_FAMILY === 'Linux' && env('SIGNUM_VPS_SYNC', false) === true,
    'admin' => (int) env('SIGNUM_VPS_ADMIN_ID', 0),
];
