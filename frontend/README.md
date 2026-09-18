# NorthMedFlow frontend

React app, scaffolded with [Vite](https://vitejs.dev/) (not Create React App — CRA is deprecated
and much slower to start up; Vite is the current standard for new React projects), styled with
[Tailwind CSS](https://tailwindcss.com/) via the `@tailwindcss/vite` plugin.

## Setup (first time)

```bash
cd frontend
npm install
```

## Run the dev server

```bash
npm run dev
```

Opens at http://localhost:5173 by default, with hot-reload (edits show up instantly without a
full page refresh).

## Build for production

```bash
npm run build
```

## Folder structure (grows from Week 4 onward)

```
src/
  main.jsx      entry point, mounts <App /> into index.html
  App.jsx       root component — routing/layout added Week 4
  ...           components/, views/, api client, etc. added as we build features
```

Testing (Jest + React Testing Library) gets scaffolded in Week 2.
