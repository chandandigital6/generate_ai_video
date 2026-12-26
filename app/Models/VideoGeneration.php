<?php
namespace App\Models;
use Illuminate\Database\Eloquent\Model;
class VideoGeneration extends Model {
 protected $fillable = ['user_id', 'video_workflow_id', 'prompt', 'negative', 'seconds', 'frames', 'width', 'height', 'seed', 'image_path', 'video_path', 'status', 'prompt_id', 'graph', 'error'];
 protected function casts(): array { return ['graph'=>'array']; }
}
