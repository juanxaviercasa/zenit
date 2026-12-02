import React, {useState} from 'react';
import {createRoot} from 'react-dom/client';
import './style.css';
function App(){const [count,setCount]=useState(0);return React.createElement('main',null,React.createElement('small',null,'JARVIS DESKTOP · PROYECTO LOCAL'),React.createElement('h1',null,'Tu aplicación React está funcionando'),React.createElement('p',null,'Edita este archivo en JARVIS. Vite actualizará la vista mientras trabajas.'),React.createElement('button',{onClick:()=>setCount(count+1)},'Probado '+count+' veces'))}
createRoot(document.getElementById('root')).render(React.createElement(App));
