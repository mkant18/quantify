#!/bin/sh
# Vercel build. api/models/ is gitignored (110 MB), so a production build from Git would ship an API that answers 503:
# refuse it. Production deploys come from the Vercel CLI in a checkout that has the weights.
set -e
echo "vercel-build: VERCEL_ENV=${VERCEL_ENV:-unset}"
m=api/models/legal-bert-cuad-int8
if [ "$VERCEL_ENV" = production ] && ! ls $m/model.onnx $m/weights-0.bin $m/weights-1.bin >/dev/null 2>&1; then
  echo "Refusing a production build without the Legal-BERT weights in $m: deploy with the Vercel CLI from a checkout that has them."
  exit 1
fi
cd web && npm ci && npm run build
