
let zipData = null;
let manifestItems = {};
let spineOrder = [];
let currentSpineIndex=5;
let tocEntries = [];

const fileInput = document.getElementById('epub-file-input');
const homeView = document.getElementById('home-view');
const readerView = document.getElementById('reader-view');

const tocList = document.getElementById('toc-list');
const chapterContainer = document.getElementById('chapter-container');



 const chapterTitleEl = document.getElementById('chapter-title');
const fileInfo = document.getElementById('file-info');
const prevBtn = document.getElementById('prev-chapter');
const nextBtn = document.getElementById('next-chapter');
const readingProgress = document.getElementById('reading-progress');

fileInput.addEventListener('change', async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    fileInfo.textContent = file.name;
    try {
        zipData = await JSZip.loadAsync(file);
        await parseEpubContainer();

 
       homeView.style.display = 'none';
        readerView.style.display = 'block';

        loadChapter(0);
    } catch (err) {
        console.error("error parsing epub:", err);
        alert("didnt work!!!i");
    }
});

document.getElementById('back-to-home').addEventListener('click', () => {
    readerView.style.display = 'none';
    homeView.style.display = 'block';


    fileInput.value = '';
    fileInfo.textContent = 'No file selected';

});

async function parseEpubContainer() {
    const containerFile = zipData.file("META-INF/container.xml");
    if (!containerFile) throw new Error("aint no META-INF/container.xml");

    const containerXmlText = await containerFile.async("text");
    const parser = new DOMParser();
    const containerDoc = parser.parseFromString(containerXmlText, "text/xml");
    const rootfile = containerDoc.querySelector("rootfile");

    const opfPath = rootfile.getAttribute("full-path");

    const opfFile = zipData.file(opfPath);
    	if (!opfFile) throw new Error("missing OPF file");
    const opfDir = opfPath.substring(0, opfPath.lastIndexOf('/') + 1);


    const opfText = await opfFile.async("text");
     const opfDoc = parser.parseFromString(opfText, "text/xml");

    //list of elements
    manifestItems = {};
    const items = opfDoc.querySelectorAll("manifest > item");
    items.forEach(item => {
        const id = item.getAttribute("id");
        let href = item.getAttribute("href");
        const mediaType = item.getAttribute("media-type");
        manifestItems[id] = { href: opfDir + href, mediaType };
    });

    spineOrder = [];
    const spineRefs = opfDoc.querySelectorAll("spine > itemref");
    //list of pages
spineRefs.forEach(ref => {
        const idref = ref.getAttribute("idref");
        if (manifestItems[idref]) {
            spineOrder.push(manifestItems[idref].href);
        }
    });
    //list of chapters
    tocEntries = [];
    spineOrder.forEach((href, idx) => {
        tocEntries.push({ title: `Chapter ${idx + 1}`, href: href });
    });
    renderTOC();
}

function renderTOC() {
    tocList.innerHTML = '';
    tocEntries.forEach((entry, index) => {
        const btn = document.createElement('button');
        if (index === currentSpineIndex) {
            btn.style.fontWeight = 'bold';
        }
        btn.textContent = entry.title;
        btn.addEventListener('click', () => loadChapter(index));
   
     tocList.appendChild(btn);
    });
}

async function loadChapter(index) {
    if (index < 0 || index >= spineOrder.length) return;
    currentSpineIndex = index;

    const href = spineOrder[index];
    const file = zipData.file(href);
    if (file) {
        const htmlContent = await file.async("text");
        const parser = new DOMParser();
        const doc = parser.parseFromString(htmlContent, "text/html");

        //OMG I RXDYCFUVGIBHOUIVGYCF HATE IMAGES WHATTTTDIGSOAIDBIUO
        const chapterDir = href.substring(0, href.lastIndexOf('/') + 1);
        const images = doc.querySelectorAll('img');
        
        for (let img of images) {
            const src = img.getAttribute('src');
            if (!src || src.startsWith('blob:') || src.startsWith('data:')) continue;

            const resolvedPath = resolvePath(chapterDir, src);
            const imageFile = zipData.file(resolvedPath);

            if (imageFile) {
                const blob = await imageFile.async("blob");
                img.src = URL.createObjectURL(blob);
            }
        }
        const bodyHTML = doc.body ? doc.body.innerHTML : htmlContent;

        chapterContainer.innerHTML = bodyHTML;
        chapterTitleEl.textContent = `Chapter ${index + 1}`;
        readingProgress.textContent = `Page ${index + 1} of ${spineOrder.length}`;

        prevBtn.disabled = currentSpineIndex === 0;
        nextBtn.disabled = currentSpineIndex === spineOrder.length - 1;

        renderTOC();
        chapterContainer.scrollTop = 0;
    }
}
prevBtn.addEventListener('click', () => loadChapter(currentSpineIndex - 1));
nextBtn.addEventListener('click', () => loadChapter(currentSpineIndex + 1));

document.getElementById('toggle-sidebar').addEventListener('click', () => {
    const sidebar = document.getElementById('sidebar');
    sidebar.style.display = sidebar.style.display === 'none' ? 'block' : 'none';
});

document.getElementById('close-sidebar').addEventListener('click', () => {
    document.getElementById('sidebar').style.display = 'none';
});


function resolvePath(baseDir, relativePath) {
    const stack = baseDir.split('/').filter(Boolean); 
	    const parts = relativePath.split('/');
    for (const part of parts) {
        if (part === '.') continue;
        if (part === '..') {
            stack.pop();
        } else {
            stack.push(part);
        }
    }
    return stack.join('/');
}

