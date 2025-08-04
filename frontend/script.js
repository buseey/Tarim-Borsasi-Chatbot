// API Configuration
const API_BASE_URL = 'http://localhost:8000';

// Global Variables
let sessionId = null;

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    initializeApp();
});

// Initialize Application
async function initializeApp() {
    sessionId = generateSessionId();
    await checkAPIConnection();
    await loadStats();
    await loadExchangeRates();
    
    // Set focus to input
    document.getElementById('chatInput').focus();
}

// Generate Session ID
function generateSessionId() {
    return 'session_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
}

// Check API Connection
async function checkAPIConnection() {
    const statusIndicator = document.getElementById('connectionStatus');
    
    try {
        const response = await fetch(`${API_BASE_URL}/health`);
        if (response.ok) {
            statusIndicator.innerHTML = '<i class="fas fa-circle" style="color: #4caf50;"></i> Bağlı';
        } else {
            statusIndicator.innerHTML = '<i class="fas fa-circle" style="color: #f44336;"></i> Bağlantı Hatası';
        }
    } catch (error) {
        statusIndicator.innerHTML = '<i class="fas fa-circle" style="color: #f44336;"></i> Çevrimdışı';
        console.error('API connection error:', error);
    }
}

// Load Statistics
async function loadStats() {
    try {
        const response = await fetch(`${API_BASE_URL}/stats`);
        if (response.ok) {
            const data = await response.json();
            updateStats(data);
        }
    } catch (error) {
        console.error('Stats loading error:', error);
    }
}

// Update Statistics Display
function updateStats(data) {
    const statsContainer = document.getElementById('stats');
    
    const totalFiles = (data.data_summary?.commodity_files || 0) + (data.data_summary?.price_files || 0);
    const totalRecords = (data.data_summary?.total_commodity_records || 0) + (data.data_summary?.total_price_records || 0);
    
    statsContainer.innerHTML = `
        <div class="stat-item">
            <i class="fas fa-database"></i>
            <span>${totalFiles} veri dosyası</span>
        </div>
        <div class="stat-item">
            <i class="fas fa-chart-line"></i>
            <span>${totalRecords.toLocaleString('tr-TR')} kayıt</span>
        </div>
        <div class="stat-item">
            <i class="fas fa-robot"></i>
            <span>AI: ${data.system_status?.openrouter_api || 'Bilinmiyor'}</span>
        </div>
    `;
}

// Handle Enter Key Press
function handleKeyPress(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        sendMessage();
    }
}

// Send Message
async function sendMessage() {
    const input = document.getElementById('chatInput');
    const message = input.value.trim();
    
    if (!message) return;
    
    // Clear input
    input.value = '';
    
    // Add user message to chat
    addMessage(message, 'user');
    
    // Show loading
    const loadingId = showLoading();
    
    try {
        const response = await fetch(`${API_BASE_URL}/chat`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                question: message,
                session_id: sessionId,
                user_location: document.getElementById('cityInput').value || 'Türkiye'
            })
        });
        
        if (response.ok) {
            const data = await response.json();
            removeLoading(loadingId);
            addBotMessage(data);
        } else {
            removeLoading(loadingId);
            addMessage('Üzgünüm, bir hata oluştu. Lütfen tekrar deneyin.', 'bot');
        }
    } catch (error) {
        removeLoading(loadingId);
        addMessage('Bağlantı hatası. Lütfen internet bağlantınızı kontrol edin.', 'bot');
        console.error('Send message error:', error);
    }
}

// Send Quick Question
function sendQuickQuestion(question) {
    document.getElementById('chatInput').value = question;
    sendMessage();
}

// Add Message to Chat
function addMessage(content, type) {
    const chatMessages = document.getElementById('chatMessages');
    
    // Remove welcome message if exists
    const welcomeMessage = chatMessages.querySelector('.welcome-message');
    if (welcomeMessage) {
        welcomeMessage.remove();
    }
    
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${type}-message`;
    
    const messageHeader = document.createElement('div');
    messageHeader.className = 'message-header';
    
    if (type === 'user') {
        messageHeader.innerHTML = '<i class="fas fa-user"></i> Siz';
    } else {
        messageHeader.innerHTML = '<i class="fas fa-robot"></i> Danışman';
    }
    
    const messageContent = document.createElement('div');
    messageContent.className = 'message-content';
    messageContent.textContent = content;
    
    messageDiv.appendChild(messageHeader);
    messageDiv.appendChild(messageContent);
    
    chatMessages.appendChild(messageDiv);
    
    // Scroll to bottom
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

// Add Bot Message with Formatting
function addBotMessage(data) {
    const chatMessages = document.getElementById('chatMessages');
    
    // Remove welcome message if exists
    const welcomeMessage = chatMessages.querySelector('.welcome-message');
    if (welcomeMessage) {
        welcomeMessage.remove();
    }
    
    const messageDiv = document.createElement('div');
    messageDiv.className = 'message bot-message';
    
    const messageHeader = document.createElement('div');
    messageHeader.className = 'message-header';
    messageHeader.innerHTML = '<i class="fas fa-robot"></i> Danışman';
    
    const messageContent = document.createElement('div');
    messageContent.className = 'message-content';
    
    // Format the answer
    const formattedAnswer = formatBotAnswer(data.answer);
    messageContent.innerHTML = formattedAnswer;
    
    // Add risk badge
    if (data.risk_level) {
        const riskBadge = createRiskBadge(data.risk_level);
        messageContent.appendChild(riskBadge);
    }
    
    messageDiv.appendChild(messageHeader);
    messageDiv.appendChild(messageContent);
    
    chatMessages.appendChild(messageDiv);
    
    // Scroll to bottom
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

// Format Bot Answer
function formatBotAnswer(answer) {
    // Replace line breaks
    let formatted = answer.replace(/\n/g, '<br>');
    
    // Bold headers (words followed by colon)
    formatted = formatted.replace(/([A-ZÇĞİÖŞÜ\s]+):/g, '<strong>$1:</strong>');
    
    // Convert bullet points
    formatted = formatted.replace(/- /g, '• ');
    
    return formatted;
}

// Create Risk Badge
function createRiskBadge(riskLevel) {
    const badge = document.createElement('span');
    badge.className = 'risk-badge';
    
    switch(riskLevel.toLowerCase()) {
        case 'düşük':
            badge.className += ' risk-low';
            badge.textContent = 'Düşük Risk';
            break;
        case 'orta':
            badge.className += ' risk-medium';
            badge.textContent = 'Orta Risk';
            break;
        case 'yüksek':
            badge.className += ' risk-high';
            badge.textContent = 'Yüksek Risk';
            break;
        default:
            badge.textContent = riskLevel;
    }
    
    return badge;
}

// Show Loading Animation
function showLoading() {
    const chatMessages = document.getElementById('chatMessages');
    const loadingDiv = document.createElement('div');
    const loadingId = 'loading_' + Date.now();
    
    loadingDiv.id = loadingId;
    loadingDiv.className = 'message bot-message';
    loadingDiv.innerHTML = `
        <div class="message-header">
            <i class="fas fa-robot"></i> Danışman
        </div>
        <div class="loading-dots">
            <span></span>
            <span></span>
            <span></span>
        </div>
    `;
    
    chatMessages.appendChild(loadingDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    
    return loadingId;
}

// Remove Loading Animation
function removeLoading(loadingId) {
    const loadingDiv = document.getElementById(loadingId);
    if (loadingDiv) {
        loadingDiv.remove();
    }
}

// Get Weather Analysis
async function getWeatherAnalysis() {
    const city = document.getElementById('cityInput').value;
    const crop = document.getElementById('cropSelect').value;
    
    if (!city || !crop) {
        alert('Lütfen şehir ve ürün seçin.');
        return;
    }
    
    const question = `${city} şehrinde ${crop} için hava durumu risk analizi`;
    
    // Show loading
    const loadingId = showLoading();
    
    // Add user message
    addMessage(question, 'user');
    
    try {
        const response = await fetch(`${API_BASE_URL}/weather`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                question: question,
                city: city,
                crop: crop,
                analysis_type: 'single',
                include_weather: true
            })
        });
        
        if (response.ok) {
            const data = await response.json();
            removeLoading(loadingId);
            
            // Format weather analysis response
            const weatherMessage = {
                answer: data.ai_analysis || 'Hava durumu analizi yapılamadı.',
                risk_level: extractRiskLevel(data.ai_analysis)
            };
            
            addBotMessage(weatherMessage);
        } else {
            removeLoading(loadingId);
            addMessage('Hava durumu analizi yapılamadı. Lütfen tekrar deneyin.', 'bot');
        }
    } catch (error) {
        removeLoading(loadingId);
        addMessage('Hava durumu servisi bağlantı hatası.', 'bot');
        console.error('Weather analysis error:', error);
    }
}

// Extract Risk Level from Text
function extractRiskLevel(text) {
    if (!text) return null;
    
    const lowerText = text.toLowerCase();
    
    if (lowerText.includes('yüksek risk') || lowerText.includes('yüksek')) {
        return 'Yüksek';
    } else if (lowerText.includes('orta risk') || lowerText.includes('orta')) {
        return 'Orta';
    } else if (lowerText.includes('düşük risk') || lowerText.includes('düşük')) {
        return 'Düşük';
    }
    
    return null;
}

// Load Exchange Rates
async function loadExchangeRates() {
    try {
        const response = await fetch(`${API_BASE_URL}/geopolitical/exchange-rates`);
        if (response.ok) {
            const data = await response.json();
            displayExchangeRates(data.data);
        }
    } catch (error) {
        console.error('Exchange rates loading error:', error);
        document.getElementById('exchangeRates').innerHTML = 
            '<div class="loading-small">Döviz kurları yüklenemedi</div>';
    }
}

// Display Exchange Rates
function displayExchangeRates(ratesData) {
    const container = document.getElementById('exchangeRates');
    if (!ratesData || !ratesData.rates) {
        container.innerHTML = '<div class="loading-small">Veri bulunamadı</div>';
        return;
    }
    
    let html = '';
    for (const [currency, rate] of Object.entries(ratesData.rates)) {
        html += `
            <div class="exchange-rate-item">
                <span class="currency-code">${currency}/TRY</span>
                <span class="currency-value">${rate.toFixed(2)} ₺</span>
            </div>
        `;
    }
    
    container.innerHTML = html;
}

// Get Geopolitical Report
async function getGeopoliticalReport() {
    const loadingId = showLoading();
    
    try {
        const response = await fetch(`${API_BASE_URL}/geopolitical/report`);
        if (response.ok) {
            const data = await response.json();
            removeLoading(loadingId);
            
            // Format and display report
            const reportMessage = {
                answer: data.report,
                risk_level: null
            };
            
            addBotMessage(reportMessage);
        } else {
            removeLoading(loadingId);
            addMessage('Jeopolitik rapor alınamadı.', 'bot');
        }
    } catch (error) {
        removeLoading(loadingId);
        addMessage('Jeopolitik servis bağlantı hatası.', 'bot');
        console.error('Geopolitical report error:', error);
    }
}

// Auto-refresh connection status every 30 seconds
setInterval(checkAPIConnection, 30000);

// Auto-refresh exchange rates every 5 minutes
setInterval(loadExchangeRates, 300000);