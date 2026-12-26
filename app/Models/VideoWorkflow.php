<?php
namespace App\Models;
use Illuminate\Database\Eloquent\Model;
class VideoWorkflow extends Model {
 protected $fillable = ['name', 'mode', 'graph', 'mapping', 'fps', 'max_seconds'];
 protected function casts(): array { return ['graph'=>'array','mapping'=>'array']; }
}
