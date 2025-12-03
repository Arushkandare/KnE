import React, { useState, useEffect } from "react";
import axios from "axios";
import "./App.css";

function App() {
    const [selectedDocuments, setSelectedDocuments] = useState([]);      
    const [documentSummary, setDocumentSummary] = useState("");         
    const [documentText, setDocumentText] = useState("");               
    const [errorMessage, setErrorMessage] = useState("");               
    const [isSummarizing, setIsSummarizing] = useState(false);         
    const [processedFiles, setProcessedFiles] = useState([]);          
    const [searchKeywords, setSearchKeywords] = useState([]);         
    
    const [question, setQuestion] = useState("");                       
    const [answer, setAnswer] = useState(null);                         
    const [isAsking, setIsAsking] = useState(false);                   
    const [showQASection, setShowQASection] = useState(false);         
    const [useWebSearch, setUseWebSearch] = useState(true);             
    const [webSources, setWebSources] = useState([]);                   
    const [isLoadingWebSources, setIsLoadingWebSources] = useState(false); 
    
    const [sampleQA, setSampleQA] = useState([]);                       
    
    useEffect(() => {
        setSampleQA([
            {
                question: "What is the main purpose of this application?",
                answer: "To summarize documents, extract key information, and answer questions based on document content and web sources."
            },
            {
                question: "What file types can I upload?",
                answer: "You can upload PDF, TXT, PNG, JPG, and JPEG files for processing and summarization."
            },
            {
                question: "How does the question answering feature work?",
                answer: "The application uses Google Gemini AI to answer questions about your document's content and can enhance answers with relevant web information."
            }
        ]);
    }, []);
    
    const handleDocumentSelection = (event) => {
        const uploadedDocuments = Array.from(event.target.files);
        
        const validFiles = uploadedDocuments.filter(file => 
            file.type === 'application/pdf' || 
            file.type === 'text/plain' ||
            file.type === 'image/png' ||
            file.type === 'image/jpeg'
        );
        
        if (validFiles.length === 0) {
            setErrorMessage("Please upload valid PDF, TXT, or image files.");
            setSelectedDocuments([]);
        } else {
            setSelectedDocuments(validFiles);
            setErrorMessage(""); 
            setDocumentSummary("");
            setDocumentText("");
            setAnswer(null);
            setShowQASection(false);
            setProcessedFiles([]);
            setWebSources([]);
            setSearchKeywords([]);
        }
    };

    const handleSummarizeDocument = async () => {
        if (selectedDocuments.length === 0) {
            setErrorMessage("Please upload at least one document.");
            return;
        }

        setErrorMessage("");
        setDocumentSummary("");
        setDocumentText("");
        setAnswer(null);
        setIsSummarizing(true);
        setShowQASection(false);
        setProcessedFiles([]);
        setWebSources([]);
        setSearchKeywords([]);

        const documentData = new FormData();
        
        if (selectedDocuments.length > 1) {
            selectedDocuments.forEach(doc => {
                documentData.append("files[]", doc);
            });
        } else {
            documentData.append("file", selectedDocuments[0]);
        }

        try {
            const apiResponse = await axios.post(
                "http://127.0.0.1:5000/summarize", 
                documentData, 
                {
                    headers: { "Content-Type": "multipart/form-data" },
                    timeout: 120000, 
                }
            );
            
            setDocumentSummary(apiResponse.data.summary || "No summary available.");
            
            if (apiResponse.data.document_text) {
                setDocumentText(apiResponse.data.document_text);
                setShowQASection(true);
            }
            
            if (apiResponse.data.processed_files) {
                setProcessedFiles(apiResponse.data.processed_files);
            }
            
            if (apiResponse.data.sample_qa) {
                setSampleQA(apiResponse.data.sample_qa);
            }
            
            if (apiResponse.data.search_keywords) {
                setSearchKeywords(apiResponse.data.search_keywords.split(',').map(kw => kw.trim()));
            }
        } catch (error) {
            setErrorMessage(
                error.response?.data?.error || 
                "Failed to summarize the document(s). Please try again."
            );
        } finally {
            setIsSummarizing(false);
        }
    };
    
    const handleAskQuestion = async (e) => {
        e.preventDefault();
        
        if (!question.trim()) {
            setErrorMessage("Please enter a question.");
            return;
        }
        
        if (!documentText) {
            setErrorMessage("No document content available for question answering.");
            return;
        }
        
        setErrorMessage("");
        setIsAsking(true);
        setWebSources([]);
        
        try {
            const askResponse = await axios.post(
                "http://127.0.0.1:5000/ask",
                {
                    question: question,
                    document_text: documentText,
                    use_web: useWebSearch
                },
                { timeout: 60000 } 
            );
            
            setAnswer(askResponse.data);
            
            if (askResponse.data.web_sources) {
                setWebSources(askResponse.data.web_sources);
            }
        } catch (error) {
            setErrorMessage(
                error.response?.data?.error || 
                "Failed to answer the question. Please try again."
            );
            setAnswer(null);
        } finally {
            setIsAsking(false);
        }
    };
    
    const handleUseSampleQuestion = (sampleQuestion) => {
        setQuestion(sampleQuestion);
    };
    
    const handleWebSearch = async (keyword) => {
        setIsLoadingWebSources(true);
        setWebSources([]);
        
        try {
            const searchResponse = await axios.post(
                "http://127.0.0.1:5000/web_search",
                { query: keyword },
                { timeout: 10000 }
            );
            
            if (searchResponse.data.results) {
                setWebSources(searchResponse.data.results);
            }
        } catch (error) {
            setErrorMessage("Failed to fetch web results. Please try again.");
        } finally {
            setIsLoadingWebSources(false);
        }
    };

    return (
        <div className="container">
            <h1 className="title">Knowledge Extraction</h1>
            <p className="subtitle">Upload documents to generate a summary and ask questions</p>
            
            <div className="features-card">
                <h3 className="features-title">Supported Features</h3>
                <ul className="features-list">
                    <li><span className="feature-icon">📄</span>Document processing</li>
                    <li><span className="feature-icon">👁️</span> Image text extraction (OCR)</li>
                    <li><span className="feature-icon">📝</span> Smart summarization of content</li>
                    <li><span className="feature-icon">🧠</span> Q&A</li>
                    <li><span className="feature-icon">🔍</span> Web search integration</li>
                </ul>
            </div>
            
            <div className="upload-section">
                <label className="file-label">
                    <input 
                        type="file" 
                        onChange={handleDocumentSelection} 
                        accept=".pdf,.txt,.png,.jpg,.jpeg"
                        className="file-input"
                        multiple
                    />
                    <span className="file-button">Choose Files</span>
                    <span className="file-name">
                        {selectedDocuments.length > 0 
                            ? `${selectedDocuments.length} file(s) selected` 
                            : "No files selected"}
                    </span>
                </label>
                <button 
                    onClick={handleSummarizeDocument} 
                    disabled={selectedDocuments.length === 0 || isSummarizing}
                    className="submit-button"
                >
                    {isSummarizing ? "Processing..." : "Analyze Documents"}
                </button>
            </div>
            
            {selectedDocuments.length > 0 && (
                <div className="selected-files">
                    <h4 className="files-heading">Selected Files:</h4>
                    <ul className="files-list">
                        {selectedDocuments.map((file, index) => (
                            <li key={index} className="file-item">
                                <span className="file-icon">
                                    {file.type === 'application/pdf' ? '📄' : 
                                     file.type === 'text/plain' ? '📝' : '🖼️'}
                                </span>
                                {file.name}
                            </li>
                        ))}
                    </ul>
                </div>
            )}
            
            {errorMessage && (
                <div className="error-container">
                    <p className="error-message">{errorMessage}</p>
                </div>
            )}
            
            {processedFiles.length > 0 && (
                <div className="processed-files">
                    <h4 className="processed-heading">Processed Files:</h4>
                    <ul className="processed-list">
                        {processedFiles.map((fileName, index) => (
                            <li key={index} className="processed-item">
                                <span className="check-icon">✓</span>
                                {fileName}
                            </li>
                        ))}
                    </ul>
                </div>
            )}
            
            {documentSummary && (
                <div className="summary-section">
                    <h3 className="section-title">Document Summary</h3>
                    <div className="content-box">
                        <p className="content-text">{documentSummary}</p>
                    </div>
                    
                    {searchKeywords.length > 0 && (
                        <div className="keywords-section">
                            <h4 className="keywords-heading">Key Topics:</h4>
                            <div className="keywords-container">
                                {searchKeywords.map((keyword, index) => (
                                    <button 
                                        key={index} 
                                        className="keyword-tag"
                                        onClick={() => handleWebSearch(keyword)}
                                    >
                                        {keyword} 🔍
                                    </button>
                                ))}
                            </div>
                        </div>
                    )}
                </div>
            )}
            
            {showQASection && (
                <div className="qa-section">
                    <h3 className="section-title">Ask Questions About This Document</h3>
                    
                    <div className="web-toggle">
                        <label className="toggle-label">
                            <input
                                type="checkbox"
                                checked={useWebSearch}
                                onChange={() => setUseWebSearch(!useWebSearch)}
                                className="toggle-input"
                            />
                            <span className="toggle-switch"></span>
                            <span className="toggle-text">Include web search results</span>
                        </label>
                    </div>
                    
                    {sampleQA.length > 0 && (
                        <div className="sample-questions">
                            <h4 className="sample-heading">Try Sample Questions:</h4>
                            <div className="sample-buttons">
                                {sampleQA.map((qa, index) => (
                                    <button 
                                        key={index}
                                        onClick={() => handleUseSampleQuestion(qa.question)}
                                        className="sample-button"
                                    >
                                        {qa.question}
                                    </button>
                                ))}
                            </div>
                        </div>
                    )}
                    
                    <form onSubmit={handleAskQuestion} className="question-form">
                        <input
                            type="text"
                            value={question}
                            onChange={(e) => setQuestion(e.target.value)}
                            placeholder="Ask a question about the document..."
                            className="question-input"
                            disabled={isAsking}
                        />
                        <button 
                            type="submit" 
                            className="ask-button"
                            disabled={isAsking || !question.trim()}
                        >
                            {isAsking ? "Finding Answer..." : "Ask"}
                        </button>
                    </form>
                    
                    {answer && (
                        <div className="answer-container">
                            <div className="answer-header">
                                <h4 className="answer-title">Answer</h4>
                                <div className="model-info">
                                    {answer.model && (
                                        <span className="model-badge">
                                            {answer.model === "gemini-pro" ? "Google Gemini" : "AI Model"}
                                        </span>
                                    )}
                                    {answer.confidence > 0 && (
                                        <span className="confidence-badge" style={{
                                            backgroundColor: answer.confidence > 75 ? '#4CAF50' : 
                                                        answer.confidence > 50 ? '#FF9800' : '#F44336'
                                        }}>
                                            {answer.confidence}% Confidence
                                        </span>
                                    )}
                                    {answer.has_web_data && (
                                        <span className="web-badge">Web Enhanced</span>
                                    )}
                                </div>
                            </div>
                            <p className="answer-text">{answer.answer}</p>
                        </div>
                    )}
                    
                    {webSources.length > 0 && (
                        <div className="web-sources-section">
                            <h4 className="web-sources-heading">Related Web Sources</h4>
                            <div className="web-sources-container">
                                {webSources.map((source, index) => (
                                    <div key={index} className="web-source-card">
                                        <h5 className="source-title">{source.title}</h5>
                                        <p className="source-snippet">{source.snippet}</p>
                                        <a 
                                            href={source.link} 
                                            target="_blank" 
                                            rel="noopener noreferrer"
                                            className="source-link"
                                        >
                                            View Source
                                        </a>
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}
                    
                    {isLoadingWebSources && (
                        <div className="loading-sources">
                            <p>Loading web sources...</p>
                        </div>
                    )}
                </div>
            )}
        </div>
    );
}

export default App;