(function () {
  "use strict";

  // ========== DOM 引用 ==========
  const textInput = document.getElementById("textInput");
  const openBtn = document.getElementById("openHandwriteBtn");
  const overlay = document.getElementById("handwritingOverlay");
  const canvasEl = document.getElementById("signatureCanvas");
  const clearBtn = document.getElementById("clearBtn");
  const undoBtn = document.getElementById("undoBtn");
  const saveBtn = document.getElementById("saveBtn");
  const insertBtn = document.getElementById("insertBtn");
  const closeBtn = document.getElementById("closeBtn");
  const resultPreview = document.getElementById("resultPreview");
  const resultText = document.getElementById("resultText");
  const clearResultBtn = document.getElementById("clearResultBtn");
  const editResultBtn = document.getElementById("editResultBtn");

  // ========== 状态 ==========
  let signaturePad = null;
  let isRecognizing = false;
  let recognizedText = "";

  // 根据容器宽度动态设置画布尺寸，保持 2:1 比例
  function initCanvas() {
    var dpr = window.devicePixelRatio || 1;
    var wrapper = canvasEl.parentElement;
    var wrapperWidth = wrapper.clientWidth;

    // 画布 CSS 宽度占满容器，高度按 2:1 比例
    var cssWidth = Math.min(wrapperWidth, 1200);
    var cssHeight = Math.round(cssWidth / 2);

    canvasEl.width = cssWidth * dpr;
    canvasEl.height = cssHeight * dpr;
    canvasEl.style.width = cssWidth + "px";
    canvasEl.style.height = cssHeight + "px";

    var ctx = canvasEl.getContext("2d");
    ctx.scale(dpr, dpr);

    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, cssWidth, cssHeight);

    // 重新绑定签名板（如果已存在则更新尺寸）
    if (signaturePad) {
      signaturePad.clear();
    }
  }

  function createSignaturePad() {
    initCanvas();

    signaturePad = new SignaturePad(canvasEl, {
      penColor: "#2c3e50",
      minWidth: 2,
      maxWidth: 4,
      velocityFilterWeight: 0.7,
      backgroundColor: "rgba(255, 255, 255, 0)",
    });

    signaturePad.addEventListener("endStroke", function () {
      updateButtons();
    });
  }

  // ========== 打开/关闭画板 ==========
  function openPad() {
    overlay.classList.remove("hidden");
    createSignaturePad();
    clearResult();
    updateButtons();
  }

  function closePad() {
    overlay.classList.add("hidden");
    if (signaturePad) {
      signaturePad.off();
      signaturePad = null;
    }
  }

  // ========== 操作方法 ==========
  function clearCanvas() {
    if (signaturePad) {
      signaturePad.clear();
    }
    clearResult();
    updateButtons();
  }

  function undoLastStroke() {
    if (!signaturePad) return;

    var data = signaturePad.toData();
    if (data && data.length > 0) {
      data.pop();
      signaturePad.fromData(data);
    }
    updateButtons();
  }

  function saveAsImage() {
    if (!signaturePad || signaturePad.isEmpty()) {
      alert("请先在画板上书写内容");
      return;
    }

    var dataURL = signaturePad.toDataURL();
    showPreviewImage(dataURL);
    const base64Image = dataURL;  // 只保留纯 Base64 数据
    
    // 准备发送的数据
    const requestData = {
        image: base64Image,
        filename: `handwriting-${Date.now()}.png`
    };
    fetch("/image-ocr",{
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify(requestData)
    })    
    .then(response => response.json())
    .then(data => {
      console.log('后端响应:', data);
        if (data.success) {
            console.log('识别结果:', data.text);
            alert(`识别结果: ${data.text}`);
        } else {
            console.error('识别失败:', data.message);
            alert(`识别失败: ${data.message}`);
        }
    })
    .catch(error => {
        console.error('请求错误:', error);
        alert('请求后端服务失败');
    });

    // var link = document.createElement("a");
    // link.download = "handwriting-" + Date.now() + ".png";
    // link.href = dataURL;
    // link.click();
  }

  // ========== 核心：识别文字 ==========
  function recognizeAndInsert() {
    if (!signaturePad || signaturePad.isEmpty()) {
      alert("请先在画板上书写内容");
      return;
    }

    if (isRecognizing) return;

    isRecognizing = true;
    recognizedText = "";
    updateButtons();
    showRecognizing();

    var data = signaturePad.toData();

    fetch("/write-board", {
      method: "POST",
      body: JSON.stringify({ strokes: data }),
      headers: { "Content-Type": "application/json" },
    })
      .then(function (response) {
        if (!response.ok) {
          throw new Error("服务端响应异常 (" + response.status + ")");
        }
        return response.json();
      })
      .then(function (result) {
        console.log("识别完成:", result);

        if (result.text && result.text.trim().length > 0) {
          recognizedText = result.text;
          showRecognizedResult(result.text, result.elapsed_ms);
        } else {
          showRecognizedResult("", 0);
          alert("未能识别到文字，请重新书写（可尝试写大一些、笔画更连贯）");
        }
      })
      .catch(function (error) {
        console.error("识别请求失败:", error);
        alert("识别失败: " + error.message);
        hideResult();
      })
      .finally(function () {
        isRecognizing = false;
        updateButtons();
      });
  }

  // ========== 结果展示 ==========

  // 显示识别中状态
  function showRecognizing() {
    resultPreview.classList.remove("hidden");
    resultText.innerHTML =
      '<div class="recognizing-spinner"></div>' +
      '<span class="recognizing-text">正在识别中...</span>';
    resultPreview.querySelector(".result-header span").textContent = "🔍 识别中";
  }

  // 显示识别结果
  function showRecognizedResult(text, elapsedMs) {
    resultPreview.classList.remove("hidden");

    if (text) {
      resultPreview.querySelector(".result-header span").textContent = "📝 识别结果";
      var timeInfo = elapsedMs ? ' <span class="time-info">(' + elapsedMs + 'ms)</span>' : "";
      resultText.innerHTML = '<div class="recognized-text">' + escapeHtml(text) + "</div>" + timeInfo;
    } else {
      resultPreview.querySelector(".result-header span").textContent = "📝 识别结果";
      resultText.innerHTML = '<div class="no-result">未识别到文字</div>';
    }
  }

  // 显示图片预览（保存图片时用）
  function showPreviewImage(dataURL) {
    resultPreview.classList.remove("hidden");
    resultPreview.querySelector(".result-header span").textContent = "🖼️ 图片预览";
    resultText.innerHTML = '<img src="' + dataURL + '" alt="手写预览" class="preview-img" />';
  }

  function clearResult() {
    resultPreview.classList.add("hidden");
    resultText.innerHTML = "";
    recognizedText = "";
  }

  function hideResult() {
    resultPreview.classList.add("hidden");
    resultText.innerHTML = "";
  }

  // ========== 编辑结果 ==========
  function editResult() {
    if (!recognizedText) {
      alert("暂无可编辑的识别结果");
      return;
    }
    var newText = prompt("编辑识别结果:", recognizedText);
    if (newText !== null) {
      recognizedText = newText;
      resultText.querySelector(".recognized-text").textContent = newText;
    }
  }

  // ========== 更新按钮状态 ==========
  function updateButtons() {
    if (isRecognizing) {
      insertBtn.disabled = true;
      insertBtn.innerHTML = "🔍 识别中...";
      undoBtn.disabled = true;
      saveBtn.disabled = true;
      clearBtn.disabled = true;
      return;
    }

    insertBtn.disabled = false;
    insertBtn.innerHTML = "✅ 识别文字";
    saveBtn.disabled = false;
    clearBtn.disabled = false;

    if (signaturePad) {
      undoBtn.disabled = signaturePad.isEmpty();
    }
  }

  // ========== 工具函数 ==========
  function escapeHtml(str) {
    var div = document.createElement("div");
    div.appendChild(document.createTextNode(str));
    return div.innerHTML;
  }

  // ========== 事件绑定 ==========
  openBtn.addEventListener("click", openPad);
  closeBtn.addEventListener("click", closePad);
  clearBtn.addEventListener("click", clearCanvas);
  undoBtn.addEventListener("click", undoLastStroke);
  saveBtn.addEventListener("click", saveAsImage);
  insertBtn.addEventListener("click", recognizeAndInsert);
  clearResultBtn.addEventListener("click", clearResult);
  editResultBtn.addEventListener("click", editResult);

  // 点击 overlay 背景关闭
  overlay.addEventListener("click", function (e) {
    if (e.target === overlay) {
      closePad();
    }
  });

  // 键盘快捷键
  document.addEventListener("keydown", function (e) {
    if (overlay.classList.contains("hidden")) return;

    if (e.key === "Escape") {
      closePad();
    } else if (e.ctrlKey && e.key === "z") {
      e.preventDefault();
      undoLastStroke();
    }
  });
})();
