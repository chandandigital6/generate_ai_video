<?php

namespace App\Http\Middleware;

use Closure;
use Illuminate\Http\Request;

class VideoAccess
{
    public function handle(Request $request, Closure $next)
    {
        if (! $request->user()) {
            return redirect()->guest(route('login'));
        }

        return $next($request);
    }
}
