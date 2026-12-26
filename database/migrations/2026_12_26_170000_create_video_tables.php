<?php
use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;
return new class extends Migration {
 public function up(): void {
  Schema::create('video_workflows', function(Blueprint $t) {
   $t->id(); $t->string('name'); $t->string('mode'); $t->json('graph'); $t->json('mapping'); $t->unsignedInteger('fps')->default(16); $t->unsignedInteger('max_seconds')->default(5); $t->timestamps();
  });
  Schema::create('video_generations', function(Blueprint $t) {
   $t->id(); $t->foreignId('user_id')->constrained()->cascadeOnDelete(); $t->foreignId('video_workflow_id')->constrained();
   $t->text('prompt'); $t->text('negative')->nullable(); $t->unsignedInteger('seconds'); $t->unsignedInteger('frames'); $t->unsignedInteger('width'); $t->unsignedInteger('height'); $t->unsignedBigInteger('seed');
   $t->string('image_path')->nullable(); $t->string('video_path')->nullable(); $t->string('status')->default('pending')->index(); $t->string('prompt_id')->nullable(); $t->json('graph'); $t->text('error')->nullable(); $t->timestamps();
  });
 }
 public function down(): void { Schema::dropIfExists('video_generations'); Schema::dropIfExists('video_workflows'); }
};
