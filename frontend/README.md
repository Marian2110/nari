# Narada Chatbot Frontend

This README contains specific instructions for setting up and developing the frontend component of the Narada Chatbot project.

## Overview

The frontend is built with Vue 3 and TypeScript, using Tailwind CSS for styling and Vite as the build tool.

## Recommended IDE Setup

[VSCode](https://code.visualstudio.com/) + [Volar](https://marketplace.visualstudio.com/items?itemName=Vue.volar) (and
disable Vetur).

## Type Support for `.vue` Imports in TS

TypeScript cannot handle type information for `.vue` imports by default, so we replace the `tsc` CLI with `vue-tsc` for
type checking. In editors, we need [Volar](https://marketplace.visualstudio.com/items?itemName=Vue.volar) to make the
TypeScript language service aware of `.vue` types.

## Customize Configuration

See [Vite Configuration Reference](https://vitejs.dev/config/).

## Project Setup

```sh
npm install
```

### Compile and Hot-Reload for Development

```sh
npm run dev
```

### Type-Check, Compile and Minify for Production

```sh
npm run build
```

### Lint with [ESLint](https://eslint.org/)

```sh
npm run lint
```

## Development Guidelines

### Component Structure

Components follow the Vue 3 Composition API pattern, using TypeScript for type safety.

### Styling

The project uses Tailwind CSS for styling. Custom styles should be added to the appropriate CSS files in the `assets` directory.

### API Integration

The frontend communicates with the backend API using the service modules in the `services` directory.

#### Environment Detection

The API configuration in `src/services/api.ts` automatically detects the environment:

- **Local Development**: Connects directly to `http://localhost:8080/api/`
- **Production**: Uses nginx proxy routes (`/api/`) 

This eliminates the need for manual configuration changes between environments.

#### API Services

- **`chatAPI`**: Handles streaming chat communication via Server-Sent Events
- **`documentsAPI`**: Manages document upload, search, and processing

For more information about the overall project, refer to the [main README](../README.md) in the project root.
