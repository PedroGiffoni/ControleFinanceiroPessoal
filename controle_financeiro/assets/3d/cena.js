import * as THREE from 'three';
import { GLTFLoader } from './three/examples/jsm/loaders/GLTFLoader.js';

async function montar() {
    const render = new THREE.WebGLRenderer({ alpha: true, antialias: true });
    render.setPixelRatio(Math.min(window.devicePixelRatio, 1.75));
    document.body.append(render.domElement);
    render.domElement.addEventListener('webglcontextlost', () => {
        document.title = 'Paru indisponível';
    });
    const cena = new THREE.Scene();
    const camera = new THREE.OrthographicCamera();
    camera.position.set(3.1, 2.5, 8);
    camera.lookAt(0, 1.57, 0);
    const ambiente = new THREE.HemisphereLight(0xfff8ed, 0x7787a8, 2.1);
    const principal = new THREE.DirectionalLight(0xffecd1, 2.7);
    principal.position.set(-2, 5, 5);
    const recorte = new THREE.DirectionalLight(0xbcd6ff, 2);
    recorte.position.set(3, 3, -2);
    cena.add(ambiente, principal, recorte);

    const loader = new GLTFLoader();
    const [claro, escuro, cifrao, bengala] = await Promise.all(
        ['paru-claro', 'paru-escuro', 'cifrao', 'bengala'].map(nome => loader.loadAsync(nome + '.glb'))
    );
    const personagem = claro.scene;
    personagem.position.x = -.42;
    cena.add(personagem);
    function materiais(objeto) {
        const lista = new Map();
        objeto.traverse(no => {
            if (no.isMesh) lista.set(no.material.name, no.material);
        });
        return lista;
    }
    const paletas = { claro: materiais(personagem), escuro: materiais(escuro.scene) };
    function posicionar(acessorio, x, z) {
        const suporte = new THREE.Group();
        suporte.position.set(x, 0, z);
        suporte.add(acessorio.scene);
        cena.add(suporte);
        acessorio.scene.traverse(no => {
            if (no.isMesh && /^Ouro(?:\.\d+)?$/.test(no.material.name)) no.material.metalness = .38;
        });
    }
    posicionar(cifrao, .82, -.15);
    posicionar(bengala, -1.06, .10);
    const ator = new THREE.AnimationMixer(personagem);
    const objeto = new THREE.AnimationMixer(cifrao.scene);
    const clips = new Map(claro.animations.map(clip => [clip.name, clip]));
    const olhos = [];
    personagem.traverse(no => {
        if (no.isMesh && /^(Olho|Pupila|Brilho[ _]da[ _]pupila)(?:[._]?\d+)?$/i.test(no.name)) {
            olhos.push({ no, altura: no.scale.y, y: no.position.y });
        }
    });
    let acao, giro, gesto, quadro;
    let estado, tema, ativo, reduzir, ultima = 0, espera = 0, jaGirou = false;
    let relogio = 0, proximaPiscada = 2.7, indicePiscada = 0;
    const intervalos = [3.8, 2.9, 4.7, 3.3, 5.1];

    function animar(mixer, clip, repetir) {
        const acao = mixer.clipAction(clip);
        acao.reset();
        acao.setLoop(repetir ? THREE.LoopRepeat : THREE.LoopOnce, repetir ? Infinity : 1);
        acao.clampWhenFinished = !repetir;
        return acao.play();
    }
    function desenhar() {
        render.render(cena, camera);
    }
    function expressao(abertura) {
        for (const { no, altura, y } of olhos) {
            no.scale.y = altura * abertura;
            no.position.y = .48 + (y - .48) * abertura;
        }
    }
    function piscar(delta) {
        relogio += delta;
        const fase = (relogio - proximaPiscada) / .17;
        if (fase > 1) {
            proximaPiscada = relogio + intervalos[indicePiscada++ % intervalos.length];
        }
        const fechamento = fase >= 0 && fase <= 1 ? Math.sin(Math.PI * fase) ** 2 : 0;
        expressao(1 - .95 * fechamento);
    }
    function trocarAcao(nome) {
        const clip = clips.get(nome);
        if (!clip) return;
        const anterior = acao;
        const proxima = ator.clipAction(clip);
        if (anterior === proxima) return;
        acao = animar(ator, clip, ['repouso', 'escrevendo', 'falando'].includes(nome));
        if (anterior) {
            anterior.fadeOut(.22);
            acao.fadeIn(.22);
        }
    }
    ator.addEventListener('finished', evento => {
        if (estado === 'resposta' && evento.action === acao) trocarAcao('repouso');
    });
    function rodar(agora) {
        if (!ativo || reduzir) return;
        const delta = ultima ? Math.min((agora - ultima) / 1000, .1) : 0;
        ultima = agora;
        if (estado === 'escrevendo' && !jaGirou) {
            espera += delta;
            if (espera >= 2.3) {
                jaGirou = true;
                const girar = cifrao.animations.find(clip => clip.name === 'girar');
                giro = animar(objeto, girar, false);
                gesto = animar(ator, clips.get('interagir'), false);
            }
        }
        ator.update(delta);
        objeto.update(delta);
        piscar(delta);
        desenhar();
        quadro = requestAnimationFrame(rodar);
    }
    function tamanho() {
        const largura = Math.max(innerWidth, 1);
        const altura = Math.max(innerHeight, 1);
        const vertical = Math.max(3.65, 3.15 * altura / largura);
        const horizontal = vertical * largura / altura;
        Object.assign(camera, {left: -horizontal/2, right: horizontal/2,
                              top: vertical/2, bottom: -vertical/2, near: .1, far: 30});
        camera.updateProjectionMatrix();
        render.setSize(largura, altura, false);
        desenhar();
    }
    window.addEventListener('resize', tamanho);
    window.atualizarParu = (novoEstado, novoTema, visivel, movimentoReduzido) => {
        if (tema !== novoTema) {
            tema = novoTema;
            personagem.traverse(no => {
                if (no.isMesh) no.material = paletas[tema].get(no.material.name);
            });
        }
        if (estado !== novoEstado || reduzir !== movimentoReduzido) {
            estado = novoEstado;
            reduzir = movimentoReduzido;
            espera = 0;
            jaGirou = false;
            if (reduzir) {
                ator.stopAllAction();
                objeto.stopAllAction();
                acao = undefined;
                giro?.stop();
                gesto?.stop();
                expressao(1);
            } else {
                trocarAcao(estado === 'resposta' ? 'saudacao' : estado);
            }
        }
        ativo = visivel;
        cancelAnimationFrame(quadro);
        ultima = 0;
        if (ativo) {
            desenhar();
            if (!reduzir) quadro = requestAnimationFrame(rodar);
        }
    };
    tamanho();
    document.title = 'Paru pronto';
}

montar().catch(erro => {
    console.error(erro);
    document.title = 'Paru indisponível';
});
