<?php

use Illuminate\Support\Facades\Route;

Route::view('/', 'welcome')->name('home');

Route::middleware(['auth'])->group(function () {
    Route::get('dashboard', [\App\Http\Controllers\VideoController::class, 'index'])->name('dashboard');
});

require __DIR__.'/settings.php';

Route::middleware([\App\Http\Middleware\VideoAccess::class])->prefix('videos')->name('videos.')->group(function () {
 Route::get('/', [\App\Http\Controllers\VideoController::class,'index'])->name('index');
 Route::post('/', [\App\Http\Controllers\VideoController::class,'store'])->middleware('throttle:10,1')->name('store');
 Route::post('/workflows', [\App\Http\Controllers\VideoController::class,'workflow'])->name('workflow');
 Route::get('/pod', [\App\Http\Controllers\VideoController::class,'pod'])->name('pod.status');
 Route::post('/pod', [\App\Http\Controllers\VideoController::class,'pod'])->middleware('throttle:6,1')->name('pod');
 Route::get('/{video}/status', [\App\Http\Controllers\VideoController::class,'status'])->name('status');
 Route::get('/{video}/file', [\App\Http\Controllers\VideoController::class,'file'])->name('file');
 Route::post('/{video}/cancel', [\App\Http\Controllers\VideoController::class,'cancel'])->name('cancel');
});
