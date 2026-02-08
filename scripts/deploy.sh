#!/bin/bash
# FinUp Deployment Script
# Run this script after logging in to Railway and Vercel

set -e

echo "=== FinUp Deployment Script ==="
echo ""

# Check if logged in
echo "Checking authentication..."
railway whoami || { echo "Please run: railway login"; exit 1; }
vercel whoami || { echo "Please run: vercel login"; exit 1; }

echo ""
echo "=== Step 1: Deploy API to Railway ==="
echo ""

# Initialize Railway project if not already done
if [ ! -f ".railway" ]; then
    echo "Initializing Railway project..."
    railway init
fi

# Link to existing project or create new one
railway link || railway init

# Add PostgreSQL database
echo ""
echo "Adding PostgreSQL database..."
echo "Please add a PostgreSQL database in the Railway dashboard if not already added."
echo "Press Enter to continue after adding the database..."
read

# Set environment variables
echo ""
echo "Setting environment variables..."
echo "Please set these variables in Railway dashboard:"
echo "  - FINUP_LLM_PROVIDER=openai"
echo "  - FINUP_LLM_MODEL=gpt-4o-mini"
echo "  - OPENAI_API_KEY=your-key"
echo "  - ALLOWED_ORIGINS=http://localhost:3000"
echo "  - FINUP_VERSION=v1"
echo ""
echo "The DATABASE_URL will be automatically set when you add PostgreSQL."
echo "Press Enter to continue after setting variables..."
read

# Deploy API
echo ""
echo "Deploying API..."
railway up

# Get deployment URL
API_URL=$(railway domain 2>/dev/null || echo "Check Railway dashboard for URL")
echo ""
echo "API deployed! URL: $API_URL"

echo ""
echo "=== Step 2: Deploy Frontend to Vercel ==="
echo ""

cd apps/web

# Install dependencies
npm install

# Deploy to Vercel
echo "Deploying frontend..."
vercel --prod

echo ""
echo "=== Deployment Complete ==="
echo ""
echo "Next steps:"
echo "1. Set NEXT_PUBLIC_API_URL in Vercel dashboard to your Railway API URL"
echo "2. Update ALLOWED_ORIGINS in Railway to include your Vercel URL"
echo "3. Test the application"
