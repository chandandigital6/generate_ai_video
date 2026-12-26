<?php

namespace App\Console\Commands;

use App\Models\VideoWorkflow;
use Illuminate\Console\Command;

class InstallWanWorkflow extends Command
{
    protected $signature = 'video:install-wan';
    protected $description = 'Install the supplied Wan 2.2 I2V workflow and exact input mapping';

    public function handle(): int
    {
        $file = storage_path('app/workflows/wan22_i2v.json');
        if (! is_file($file)) {
            $this->error('Missing storage/app/workflows/wan22_i2v.json. Extract the complete patch.');
            return self::FAILURE;
        }
        $data = json_decode(file_get_contents($file), true, 512, JSON_THROW_ON_ERROR);
        VideoWorkflow::updateOrCreate(['name' => $data['name']], $data);
        $this->info('Wan 2.2 Image to Video installed. Refresh your dashboard.');
        $this->comment('This imports workflow configuration only. GPU weights must already be installed.');
        return self::SUCCESS;
    }
}
