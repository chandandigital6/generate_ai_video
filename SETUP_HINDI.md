# Login + Video Dashboard testing update

Email/password login retained. Login ke baad /dashboard par full AI Video Studio khulta hai. /videos bhi same panel hai. VIDEO_ALLOWED_EMAILS / VIDEO_ADMIN_EMAIL ki restriction hata di gayi hai; VIDEO_TEST_MODE ab use nahi hota. Existing .env mein ye old fields rehne se koi effect nahi. Runpod API/gateway secret same rahenge.

Testing mein sab authenticated users ko GPU start/stop, workflow import, generation controls milenge. Har user apni history/video dekh aur download kar sakta hai. Cancel bhi sirf apni generation par. Active job ke dauran GPU Stop blocked hai. Baad mein roles/permissions add kar sakte hain.

Existing project folder mein patch ZIP extract karke same files overwrite karein. Apni .env replace NA karein.

```bash
php artisan optimize:clear
php artisan migrate
npm run build
php artisan serve
```

Second terminal:

```bash
php artisan video:work
```

If worker/server already running, Ctrl+C then restart. Login page par apne account se login karein. Fresh account chahiye toh Register. Dashboard par model/workflow, image, prompt, seconds, size, progress, preview/download, GPU controls aur workflow import milenge.

Integration abhi gateway setup + actual API workflow import mangti hai. Is update se sirf login/dashboard permissions fix hui hain, Runpod gateway khud install nahi hua. deploy folder ke gateway files upload/start karne hain. Laravel .env mein VIDEO_BRIDGE_URL / VIDEO_BRIDGE_TOKEN / RUNPOD_API_KEY / RUNPOD_POD_ID aur VIDEO_AUTO_STOP=false set karein.

Validation: static PHP parser passed; PHP/Composer absent hone se Laravel/Pest/Pint aur actual GPU tests run nahi hue. npm build needs composer-installed Flux assets. Permission tests are included, run after composer install.
