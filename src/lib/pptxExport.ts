/**
 * Zero-dependency client-side PPTX (OOXML) generator for Woojin Proposal Studio.
 * Builds a valid 16:9 widescreen PowerPoint deck (.pptx) directly in the browser
 * with Cover Slide, Space-by-Space Slides, Master Material Lists, and Master Product Lists.
 */

export interface PptxItemSpec {
  categoryLabel: string;
  brand: string;
  name: string;
  modelCode: string;
  spec: string;
  swatchColor?: string;
  spaces?: string[];
}

export interface PptxSpaceSlideData {
  spaceName: string;
  note?: string;
  renderImageJpeg?: Uint8Array;
  materials: PptxItemSpec[];
  products: PptxItemSpec[];
}

export interface PptxProposalPayload {
  projectTitle: string;
  clientName: string;
  address: string;
  area: string;
  dateLabel: string;
  companyName: string;
  companyPhone: string;
  companyAddress: string;
  spaces: PptxSpaceSlideData[];
  allMaterials: PptxItemSpec[];
  allProducts: PptxItemSpec[];
}

function escapeXml(str: string): string {
  return String(str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&apos;');
}

function hexClean(hex: string | undefined, fallback = 'E5E3DD'): string {
  const cleaned = String(hex || '').replace('#', '').trim().toUpperCase();
  return /^[0-9A-F]{6}$/.test(cleaned) ? cleaned : fallback;
}

// 1 inch = 914400 EMU. 16:9 Widescreen slide = 10 in x 5.625 in (9144000 x 5143500 EMU)
const SLIDE_W = 9144000;
const SLIDE_H = 5143500;
const EMU = 914400;
const px = (inches: number) => Math.round(inches * EMU);

function rectXml(
  id: number,
  x: number,
  y: number,
  w: number,
  h: number,
  fillHex: string,
  borderHex?: string,
  borderPt = 0.75
): string {
  const ln = borderHex
    ? `<a:ln w="${Math.round(borderPt * 12700)}"><a:solidFill><a:srgbClr val="${hexClean(borderHex)}"/></a:solidFill></a:ln>`
    : `<a:ln><a:noFill/></a:ln>`;
  return `<p:sp>
    <p:nvSpPr><p:cNvPr id="${id}" name="Rect ${id}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>
    <p:spPr>
      <a:xfrm><a:off x="${px(x)}" y="${px(y)}"/><a:ext cx="${px(w)}" cy="${px(h)}"/></a:xfrm>
      <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
      <a:solidFill><a:srgbClr val="${hexClean(fillHex)}"/></a:solidFill>
      ${ln}
    </p:spPr>
    <p:txBody><a:bodyPr/><a:lstStyle/><a:p/></p:txBody>
  </p:sp>`;
}

function textXml(
  id: number,
  x: number,
  y: number,
  w: number,
  h: number,
  text: string,
  opts: {
    sizePt?: number;
    bold?: boolean;
    color?: string;
    align?: 'l' | 'ctr' | 'r';
    valign?: 't' | 'ctr' | 'b';
  } = {}
): string {
  const sz = Math.round((opts.sizePt || 12) * 100);
  const b = opts.bold ? ' b="1"' : '';
  const color = hexClean(opts.color, '181818');
  const algn = opts.align || 'l';
  const anchor = opts.valign || 't';
  const lines = String(text || '').split('\n');
  const paragraphs = lines
    .map(
      (line) => `<a:p>
        <a:pPr algn="${algn}"/>
        <a:r>
          <a:rPr lang="ko-KR" sz="${sz}"${b} dirty="0">
            <a:solidFill><a:srgbClr val="${color}"/></a:solidFill>
            <a:latin typeface="Malgun Gothic"/>
            <a:ea typeface="Malgun Gothic"/>
          </a:rPr>
          <a:t>${escapeXml(line)}</a:t>
        </a:r>
      </a:p>`
    )
    .join('');

  return `<p:sp>
    <p:nvSpPr><p:cNvPr id="${id}" name="Text ${id}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>
    <p:spPr>
      <a:xfrm><a:off x="${px(x)}" y="${px(y)}"/><a:ext cx="${px(w)}" cy="${px(h)}"/></a:xfrm>
      <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
      <a:noFill/>
    </p:spPr>
    <p:txBody>
      <a:bodyPr wrap="square" lIns="36000" tIns="18000" rIns="36000" bIns="18000" anchor="${anchor}"/>
      <a:lstStyle/>
      ${paragraphs}
    </p:txBody>
  </p:sp>`;
}

function picXml(id: number, rId: string, x: number, y: number, w: number, h: number): string {
  return `<p:pic>
    <p:nvPicPr>
      <p:cNvPr id="${id}" name="Picture ${id}"/>
      <p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr>
      <p:nvPr/>
    </p:nvPicPr>
    <p:blipFill>
      <a:blip r:embed="${rId}"/>
      <a:stretch><a:fillRect/></a:stretch>
    </p:blipFill>
    <p:spPr>
      <a:xfrm><a:off x="${px(x)}" y="${px(y)}"/><a:ext cx="${px(w)}" cy="${px(h)}"/></a:xfrm>
      <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
    </p:spPr>
  </p:pic>`;
}

function wrapSlideXml(shapesXml: string, bgHex = 'FFFFFF'): string {
  return `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
       xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
       xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:bg><p:bgPr><a:solidFill><a:srgbClr val="${hexClean(bgHex)}"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
      ${shapesXml}
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sld>`;
}

function buildCoverSlide(data: PptxProposalPayload): string {
  let id = 2;
  const shapes: string[] = [];
  shapes.push(rectXml(id++, 0.55, 0.55, 8.9, 4.525, 'FFFFFF', 'E5E3DD', 1));
  shapes.push(rectXml(id++, 0.55, 0.55, 0.14, 4.525, '181818'));
  shapes.push(
    textXml(id++, 1.05, 1.0, 7.8, 0.35, 'WOOJIN TOTAL HOUSING · INTERIOR MATERIAL PROPOSAL', {
      sizePt: 9,
      bold: true,
      color: '737373',
    })
  );
  shapes.push(
    textXml(id++, 1.05, 1.55, 7.8, 1.15, data.projectTitle || '고객용 인테리어 제안서', {
      sizePt: 26,
      bold: true,
      color: '181818',
    })
  );
  shapes.push(rectXml(id++, 1.05, 2.85, 1.2, 0.03, '181818'));
  const metaLines = [
    `고객명: ${data.clientName || '상담 고객님'}   |   평형: ${data.area || '실측 예정'}`,
    `현장 주소: ${data.address || '부산·경남 현장'}`,
    `제안 일자: ${data.dateLabel}`,
  ].join('\n');
  shapes.push(textXml(id++, 1.05, 3.05, 7.8, 1.0, metaLines, { sizePt: 11, color: '4A4A4A' }));
  shapes.push(
    textXml(
      id++,
      1.05,
      4.35,
      7.8,
      0.55,
      `${data.companyName}  |  대표전화 ${data.companyPhone}\n${data.companyAddress}`,
      { sizePt: 9, color: '737373' }
    )
  );
  return wrapSlideXml(shapes.join('\n'), 'F8F7F4');
}

function buildSpaceSlide(
  data: PptxProposalPayload,
  space: PptxSpaceSlideData,
  slideNum: number,
  imageRelId?: string
): string {
  let id = 2;
  const shapes: string[] = [];
  // Header
  shapes.push(
    textXml(id++, 0.45, 0.28, 5.5, 0.35, `${String(slideNum).padStart(2, '0')}  ${space.spaceName}`, {
      sizePt: 17,
      bold: true,
      color: '181818',
    })
  );
  shapes.push(
    textXml(id++, 6.4, 0.32, 3.15, 0.28, data.companyName, {
      sizePt: 9,
      bold: true,
      color: '737373',
      align: 'r',
    })
  );
  shapes.push(rectXml(id++, 0.45, 0.68, 9.1, 0.015, '181818'));

  // Left Visual / Rendering Panel (real embedded JPEG if provided)
  if (imageRelId) {
    shapes.push(rectXml(id++, 0.45, 0.85, 4.35, 2.75, 'F8F7F4', 'E5E3DD', 0.75));
    shapes.push(picXml(id++, imageRelId, 0.47, 0.87, 4.31, space.note ? 2.26 : 2.71));
    if (space.note) {
      shapes.push(rectXml(id++, 0.47, 3.15, 4.31, 0.43, 'FFFFFF', 'E5E3DD', 0.5));
      shapes.push(
        textXml(id++, 0.55, 3.18, 4.15, 0.37, space.note.slice(0, 95), {
          sizePt: 8.5,
          color: '333333',
        })
      );
    }
  } else {
    shapes.push(rectXml(id++, 0.45, 0.85, 4.35, 2.75, 'F8F7F4', 'E5E3DD', 0.75));
    shapes.push(
      textXml(id++, 0.65, 1.05, 3.95, 0.3, 'SPACE DESIGN CONCEPT & RENDERING', {
        sizePt: 8.5,
        bold: true,
        color: '737373',
      })
    );
    shapes.push(
      textXml(
        id++,
        0.65,
        1.45,
        3.95,
        1.95,
        space.note ||
          `${space.spaceName} 공간 마감재 및 제품 구성 제안입니다.\n(렌더링 이미지를 첨부하면 PPTX 슬라이드에 고해상도로 함께 삽입됩니다.)`,
        { sizePt: 10.5, color: '333333' }
      )
    );
  }

  // Top-Right MATERIAL PALETTE
  shapes.push(
    textXml(id++, 5.05, 0.83, 4.5, 0.25, 'MATERIAL PALETTE · 마감재 구성', {
      sizePt: 9.5,
      bold: true,
      color: '181818',
    })
  );
  const mats = space.materials.slice(0, 6);
  mats.forEach((m, idx) => {
    const col = idx % 2;
    const row = Math.floor(idx / 2);
    const cx = 5.05 + col * 2.28;
    const cy = 1.12 + row * 0.83;
    shapes.push(rectXml(id++, cx, cy, 2.18, 0.74, 'FFFFFF', 'E5E3DD', 0.75));
    shapes.push(rectXml(id++, cx + 0.08, cy + 0.1, 0.48, 0.54, m.swatchColor || 'E5E3DD', 'D4D2CC', 0.5));
    shapes.push(
      textXml(
        id++,
        cx + 0.62,
        cy + 0.06,
        1.5,
        0.64,
        `${m.categoryLabel} · ${m.brand}\n${m.modelCode}\n${m.name.slice(0, 18)}`,
        { sizePt: 7.5, color: '181818' }
      )
    );
  });

  // Bottom PRODUCT LIST
  shapes.push(rectXml(id++, 0.45, 3.76, 9.1, 0.015, 'E5E3DD'));
  shapes.push(
    textXml(id++, 0.45, 3.84, 5.0, 0.24, 'PRODUCT LIST · 적용 제품 · 하드웨어', {
      sizePt: 9.5,
      bold: true,
      color: '181818',
    })
  );
  const prods = space.products.slice(0, 4);
  prods.forEach((p, idx) => {
    const cx = 0.45 + idx * 2.3;
    const cy = 4.12;
    shapes.push(rectXml(id++, cx, cy, 2.2, 1.05, 'F8F7F4', 'E5E3DD', 0.75));
    shapes.push(rectXml(id++, cx + 0.08, cy + 0.12, 0.36, 0.8, p.swatchColor || 'DCDAD4', 'CFCBC2', 0.5));
    shapes.push(
      textXml(
        id++,
        cx + 0.5,
        cy + 0.08,
        1.64,
        0.92,
        `${p.categoryLabel}\n${p.brand}\n${p.modelCode}\n${p.name.slice(0, 16)}`,
        { sizePt: 7.5, color: '181818' }
      )
    );
  });
  if (prods.length === 0) {
    shapes.push(
      textXml(id++, 0.45, 4.2, 8.0, 0.4, '선택된 제품·하드웨어 항목이 없습니다.', {
        sizePt: 9,
        color: '888888',
      })
    );
  }

  return wrapSlideXml(shapes.join('\n'), 'FFFFFF');
}

function buildMasterListSlides(
  data: PptxProposalPayload,
  items: PptxItemSpec[],
  titlePrefix: string
): string[] {
  if (items.length === 0) return [];
  const slides: string[] = [];
  const perPage = 4;
  for (let i = 0; i < items.length; i += perPage) {
    const pageItems = items.slice(i, i + perPage);
    const pageNo = Math.floor(i / perPage) + 1;
    let id = 2;
    const shapes: string[] = [];
    shapes.push(
      textXml(id++, 0.45, 0.28, 5.5, 0.35, `${titlePrefix} ${String(pageNo).padStart(2, '0')}`, {
        sizePt: 16,
        bold: true,
        color: '181818',
      })
    );
    shapes.push(
      textXml(id++, 6.4, 0.32, 3.15, 0.28, data.companyName, {
        sizePt: 9,
        bold: true,
        color: '737373',
        align: 'r',
      })
    );
    shapes.push(rectXml(id++, 0.45, 0.68, 9.1, 0.015, '181818'));

    pageItems.forEach((item, idx) => {
      const col = idx % 2;
      const row = Math.floor(idx / 2);
      const cx = 0.45 + col * 4.65;
      const cy = 0.92 + row * 2.02;
      shapes.push(rectXml(id++, cx, cy, 4.45, 1.82, 'FFFFFF', 'E5E3DD', 0.75));
      shapes.push(rectXml(id++, cx + 0.18, cy + 0.22, 1.15, 1.38, item.swatchColor || 'E5E3DD', 'D4D2CC', 0.5));
      shapes.push(
        textXml(id++, cx + 1.5, cy + 0.2, 2.8, 0.26, `${item.categoryLabel}  ·  ${item.brand}`, {
          sizePt: 8.5,
          color: '737373',
        })
      );
      shapes.push(
        textXml(id++, cx + 1.5, cy + 0.48, 2.8, 0.36, item.modelCode || item.name, {
          sizePt: 12,
          bold: true,
          color: '181818',
        })
      );
      shapes.push(
        textXml(
          id++,
          cx + 1.5,
          cy + 0.88,
          2.8,
          0.78,
          `${item.name}\n${item.spec}${item.spaces?.length ? `\n적용 공간: ${item.spaces.join(', ')}` : ''}`,
          { sizePt: 8.5, color: '4A4A4A' }
        )
      );
    });

    slides.push(wrapSlideXml(shapes.join('\n'), 'FFFFFF'));
  }
  return slides;
}

// Minimal CRC32 + Store-mode ZIP builder (no external dependencies)
const CRC_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let i = 0; i < 256; i++) {
    let c = i;
    for (let k = 0; k < 8; k++) {
      c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    }
    table[i] = c >>> 0;
  }
  return table;
})();

function crc32(bytes: Uint8Array): number {
  let c = 0xffffffff;
  for (let i = 0; i < bytes.length; i++) {
    c = CRC_TABLE[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
  }
  return (c ^ 0xffffffff) >>> 0;
}

function buildZipBytes(entries: { name: string; content: string | Uint8Array }[]): Uint8Array {
  const encoder = new TextEncoder();
  const localParts: Uint8Array[] = [];
  const centralParts: Uint8Array[] = [];
  let offset = 0;

  for (const entry of entries) {
    const nameBytes = encoder.encode(entry.name);
    const dataBytes =
      entry.content instanceof Uint8Array ? entry.content : encoder.encode(entry.content);
    const crc = crc32(dataBytes);

    const local = new Uint8Array(30 + nameBytes.length + dataBytes.length);
    const lv = new DataView(local.buffer);
    lv.setUint32(0, 0x04034b50, true);
    lv.setUint16(4, 20, true);
    lv.setUint16(6, 0x0800, true); // UTF-8
    lv.setUint16(8, 0, true); // Store
    lv.setUint16(10, 0, true);
    lv.setUint16(12, 0, true);
    lv.setUint32(14, crc, true);
    lv.setUint32(18, dataBytes.length, true);
    lv.setUint32(22, dataBytes.length, true);
    lv.setUint16(26, nameBytes.length, true);
    lv.setUint16(28, 0, true);
    local.set(nameBytes, 30);
    local.set(dataBytes, 30 + nameBytes.length);
    localParts.push(local);

    const central = new Uint8Array(46 + nameBytes.length);
    const cv = new DataView(central.buffer);
    cv.setUint32(0, 0x02014b50, true);
    cv.setUint16(4, 20, true);
    cv.setUint16(6, 20, true);
    cv.setUint16(8, 0x0800, true);
    cv.setUint16(10, 0, true);
    cv.setUint16(12, 0, true);
    cv.setUint16(14, 0, true);
    cv.setUint32(16, crc, true);
    cv.setUint32(20, dataBytes.length, true);
    cv.setUint32(24, dataBytes.length, true);
    cv.setUint16(28, nameBytes.length, true);
    cv.setUint16(30, 0, true);
    cv.setUint16(32, 0, true);
    cv.setUint16(34, 0, true);
    cv.setUint16(36, 0, true);
    cv.setUint32(38, 0, true);
    cv.setUint32(42, offset, true);
    central.set(nameBytes, 46);
    centralParts.push(central);

    offset += local.length;
  }

  const centralSize = centralParts.reduce((s, a) => s + a.length, 0);
  const eocd = new Uint8Array(22);
  const ev = new DataView(eocd.buffer);
  ev.setUint32(0, 0x06054b50, true);
  ev.setUint16(4, 0, true);
  ev.setUint16(6, 0, true);
  ev.setUint16(8, entries.length, true);
  ev.setUint16(10, entries.length, true);
  ev.setUint32(12, centralSize, true);
  ev.setUint32(16, offset, true);
  ev.setUint16(20, 0, true);

  const totalLen = offset + centralSize + eocd.length;
  const out = new Uint8Array(totalLen);
  let pos = 0;
  for (const p of localParts) {
    out.set(p, pos);
    pos += p.length;
  }
  for (const p of centralParts) {
    out.set(p, pos);
    pos += p.length;
  }
  out.set(eocd, pos);
  return out;
}

export function generateProposalPptxBytes(payload: PptxProposalPayload): Uint8Array {
  const slideDefs: { xml: string; mediaFile?: string }[] = [];
  const mediaEntries: { name: string; content: Uint8Array }[] = [];
  let mediaIdx = 1;

  slideDefs.push({ xml: buildCoverSlide(payload) });
  payload.spaces.forEach((sp, idx) => {
    let mediaFile: string | undefined;
    let imageRelId: string | undefined;
    if (sp.renderImageJpeg && sp.renderImageJpeg.length > 0) {
      mediaFile = `image${mediaIdx++}.jpg`;
      imageRelId = 'rId2';
      mediaEntries.push({ name: `ppt/media/${mediaFile}`, content: sp.renderImageJpeg });
    }
    slideDefs.push({
      xml: buildSpaceSlide(payload, sp, idx + 2, imageRelId),
      mediaFile,
    });
  });
  buildMasterListSlides(payload, payload.allMaterials, '자재 리스트').forEach((xml) =>
    slideDefs.push({ xml })
  );
  buildMasterListSlides(payload, payload.allProducts, '제품 리스트').forEach((xml) =>
    slideDefs.push({ xml })
  );

  const slideXmls = slideDefs.map((s) => s.xml);
  const entries: { name: string; content: string | Uint8Array }[] = [];

  const slideOverrides = slideXmls
    .map(
      (_, i) =>
        `<Override PartName="/ppt/slides/slide${i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>`
    )
    .join('');

  entries.push({
    name: '[Content_Types].xml',
    content: `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Default Extension="jpg" ContentType="image/jpeg"/>
  <Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
  <Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>
  <Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>
  <Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>
  ${slideOverrides}
</Types>`,
  });

  entries.push({
    name: '_rels/.rels',
    content: `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>
</Relationships>`,
  });

  const sldIdLst = slideXmls
    .map((_, i) => `<p:sldId id="${256 + i}" r:id="rId${i + 2}"/>`)
    .join('');

  entries.push({
    name: 'ppt/presentation.xml',
    content: `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
                xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
                xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"
                saveSubsetFonts="1">
  <p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>
  <p:sldIdLst>${sldIdLst}</p:sldIdLst>
  <p:sldSz cx="${SLIDE_W}" cy="${SLIDE_H}" type="screen16x9"/>
  <p:notesSz cx="6858000" cy="9144000"/>
</p:presentation>`,
  });

  const presRels = slideXmls
    .map(
      (_, i) =>
        `<Relationship Id="rId${i + 2}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide${i + 1}.xml"/>`
    )
    .join('');

  entries.push({
    name: 'ppt/_rels/presentation.xml.rels',
    content: `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>
  ${presRels}
</Relationships>`,
  });

  entries.push({
    name: 'ppt/slideMasters/slideMaster1.xml',
    content: `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
             xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
             xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/></p:spTree></p:cSld>
  <p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>
  <p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>
</p:sldMaster>`,
  });

  entries.push({
    name: 'ppt/slideMasters/_rels/slideMaster1.xml.rels',
    content: `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>
</Relationships>`,
  });

  entries.push({
    name: 'ppt/slideLayouts/slideLayout1.xml',
    content: `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
             xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
             xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank">
  <p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/></p:spTree></p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sldLayout>`,
  });

  entries.push({
    name: 'ppt/slideLayouts/_rels/slideLayout1.xml.rels',
    content: `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>
</Relationships>`,
  });

  entries.push({
    name: 'ppt/theme/theme1.xml',
    content: `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="Woojin Studio Theme">
  <a:themeElements>
    <a:clrScheme name="Woojin">
      <a:dk1><a:srgbClr val="181818"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>
      <a:dk2><a:srgbClr val="4A4A4A"/></a:dk2><a:lt2><a:srgbClr val="F8F7F4"/></a:lt2>
      <a:accent1><a:srgbClr val="181818"/></a:accent1><a:accent2><a:srgbClr val="8B6F4E"/></a:accent2>
      <a:accent3><a:srgbClr val="737373"/></a:accent3><a:accent4><a:srgbClr val="A39E93"/></a:accent4>
      <a:accent5><a:srgbClr val="2F4F4F"/></a:accent5><a:accent6><a:srgbClr val="C5A059"/></a:accent6>
      <a:hlink><a:srgbClr val="181818"/></a:hlink><a:folHlink><a:srgbClr val="737373"/></a:folHlink>
    </a:clrScheme>
    <a:fontScheme name="Woojin">
      <a:majorFont><a:latin typeface="Malgun Gothic"/><a:ea typeface="Malgun Gothic"/><a:cs typeface=""/></a:majorFont>
      <a:minorFont><a:latin typeface="Malgun Gothic"/><a:ea typeface="Malgun Gothic"/><a:cs typeface=""/></a:minorFont>
    </a:fontScheme>
    <a:fmtScheme name="Woojin">
      <a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>
      <a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst>
      <a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>
      <a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst>
    </a:fmtScheme>
  </a:themeElements>
</a:theme>`,
  });

  slideDefs.forEach((def, i) => {
    const imgRel = def.mediaFile
      ? `\n  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/${def.mediaFile}"/>`
      : '';
    entries.push({ name: `ppt/slides/slide${i + 1}.xml`, content: def.xml });
    entries.push({
      name: `ppt/slides/_rels/slide${i + 1}.xml.rels`,
      content: `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>${imgRel}
</Relationships>`,
    });
  });

  for (const media of mediaEntries) {
    entries.push(media);
  }

  return buildZipBytes(entries);
}
