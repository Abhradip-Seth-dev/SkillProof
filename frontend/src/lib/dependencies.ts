import type { Challenge } from '../types/api';

export interface StackDependencies {
  stack: string;
  packages: string[];
  installCommand: string;
}

export function getSuggestedDependencies(
  challenge: Challenge,
): StackDependencies[] {
  const text = [
    challenge.category ?? '',
    challenge.required_execution_environment ?? '',
    challenge.title,
    ...challenge.skills,
  ]
    .join(' ')
    .toLowerCase();

  const pyPackages = new Set<string>(['pytest']);
  const nodePackages = new Set<string>(['typescript', 'tsx']);

  if (text.includes('fastapi') || text.includes('api') || text.includes('backend') || text.includes('webhook')) {
    pyPackages.add('fastapi');
    pyPackages.add('uvicorn');
    pyPackages.add('httpx');
    pyPackages.add('pydantic');
    nodePackages.add('express');
    nodePackages.add('zod');
  }

  if (text.includes('postgres') || text.includes('sql') || text.includes('database') || text.includes('migration')) {
    pyPackages.add('sqlalchemy[asyncio]');
    pyPackages.add('asyncpg');
    pyPackages.add('alembic');
    nodePackages.add('pg');
    nodePackages.add('drizzle-orm');
  }

  if (text.includes('redis') || text.includes('cache') || text.includes('lock')) {
    pyPackages.add('redis');
    nodePackages.add('ioredis');
  }

  if (text.includes('rabbitmq') || text.includes('queue') || text.includes('worker')) {
    pyPackages.add('aio-pika');
    nodePackages.add('amqplib');
  }

  if (text.includes('jwt') || text.includes('security') || text.includes('auth') || text.includes('hmac') || text.includes('crypto')) {
    pyPackages.add('pyjwt');
    pyPackages.add('cryptography');
    nodePackages.add('jose');
  }

  if (text.includes('prometheus') || text.includes('metrics') || text.includes('observability')) {
    pyPackages.add('prometheus-client');
    nodePackages.add('prom-client');
  }

  const pyList = Array.from(pyPackages);
  const nodeList = Array.from(nodePackages);

  return [
    {
      stack: 'Python / FastAPI',
      packages: pyList,
      installCommand: `pip install --user ${pyList.join(' ')}`,
    },
    {
      stack: 'Node.js / TypeScript',
      packages: nodeList,
      installCommand: `npm install ${nodeList.join(' ')}`,
    },
  ];
}
