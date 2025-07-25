"use client"

import type React from "react"

import { useState, useEffect } from "react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { Badge } from "@/components/ui/badge"
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Upload, Search, FileText, MapPin, Calendar, Star, Download, Eye } from "lucide-react"
import { Progress } from "@/components/ui/progress"

type SearchResult = {
  name: string
  score?: number
  summary: string
  job_title?: string
  email?: string
  phone_number?: string
  linkedin?: string
  photo_base64?: string // ✅ add this
}

export default function CVSemanticSearch() {
  const [uploadProgress, setUploadProgress] = useState(0)
  const [isUploading, setIsUploading] = useState(false)
  const [searchQuery, setSearchQuery] = useState("")
  const [searchResults, setSearchResults] = useState<SearchResult[]>([])
  const [isSearching, setIsSearching] = useState(false)
  const [loading, setLoading] = useState(false)

const handleFileUpload = (event: React.ChangeEvent<HTMLInputElement>) => {
  const file = event.target.files?.[0];
  if (!file || file.type !== "application/pdf") {
    alert("Only PDF files are supported.");
    return;
  }

  setIsUploading(true);
  setUploadProgress(0);

  const formData = new FormData();
  formData.append("file", file);

  const xhr = new XMLHttpRequest();

  xhr.upload.onprogress = (event) => {
    if (event.lengthComputable) {
      const percent = Math.round((event.loaded / event.total) * 100);
      setUploadProgress(percent);
    }
  };

  xhr.onload = () => {
    setIsUploading(false);
    if (xhr.status === 200) {
      console.log("✅ Parsed result:", JSON.parse(xhr.responseText));
      setUploadProgress(100);
    } else {
      console.error("❌ Upload failed:", xhr.responseText);
      alert("Error uploading CV.");
    }
  };

  xhr.onerror = () => {
    setIsUploading(false);
    alert("Error uploading CV.");
  };

  xhr.open("POST", "http://localhost:8000/parse_cv_with_chunks");
  xhr.send(formData);
};

const handleSearch = async () => {
  if (!searchQuery.trim()) {
    setSearchResults([]); // or show a message like "Please enter a query"
    return;
  }

  setLoading(true);
  setIsSearching(true); // ✅ track search button state

  try {
    const res = await fetch("http://localhost:8000/query_match", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        job_description: searchQuery,
        required_skills: [], // Add actual skills if needed
      }),
    });

    const data = await res.json();

    console.log("Backend response:", data);

    const formattedResults = data.map((candidate: any, index: number) => ({
      cv_id: candidate.cv_id,
      name: candidate.name || "Unknown",
      job_title: candidate.title || "Unknown Title",
      email: candidate.email || "Not Provided",
      phone_number: candidate.phone_number || "Not Provided",
      linkedin: candidate.linkedin || "Not Provided",
      summary: candidate.summary || "No summary available.",
      matchScore: Math.round((candidate.matchScore || 0) * 100), // 💡 multiply by 100
      photo_base64: candidate.photo_base64 || null,
    }));

    setSearchResults(formattedResults);
  } catch (err) {
    console.error("Error fetching search results:", err);
    setSearchResults([]);
  } finally {
    setLoading(false);
    setIsSearching(false);
  }
};

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 to-slate-100">
      <div className="container mx-auto px-4 py-8">
        <div className="text-center mb-8">
          <h1 className="text-4xl font-bold text-slate-900 mb-2">CV Semantic Search</h1>
          <p className="text-lg text-slate-600">AI-powered talent discovery platform</p>
        </div>

        <Tabs defaultValue="search" className="w-full">
          <TabsList className="grid w-full grid-cols-2 mb-8">
            <TabsTrigger value="search" className="flex items-center gap-2">
              <Search className="h-4 w-4" />
              Search Talent
            </TabsTrigger>
            <TabsTrigger value="upload" className="flex items-center gap-2">
              <Upload className="h-4 w-4" />
              Upload CV
            </TabsTrigger>
          </TabsList>

          <TabsContent value="search" className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Search className="h-5 w-5" />
                  Find the Perfect Candidate
                </CardTitle>
                <CardDescription>
                  Use natural language to describe the ideal candidate you're looking for
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-2">
                  <Label htmlFor="search">Search Query</Label>
                  <Textarea
                    id="search"
                    placeholder="e.g., Senior React developer with 5+ years experience in fintech, familiar with TypeScript and AWS"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    className="min-h-[100px]"
                  />
                </div>
                <Button onClick={handleSearch} disabled={isSearching || !searchQuery.trim()} className="w-full">
                  {isSearching ? "Searching..." : "Search Candidates"}
                </Button>
              </CardContent>
            </Card>

            {searchResults.length > 0 && (
              <div className="space-y-4">
                <h2 className="text-2xl font-semibold text-slate-900">
                  Search Results ({searchResults.length})
                </h2>

                {searchResults.map((candidate) => (
                  <Card key={candidate.cv_id} className="hover:shadow-lg transition-shadow relative">
                    <CardContent className="p-6">
                      
                      {/* 🟢 Match Score Badge */}
                      <div
                        className={`absolute top-4 right-4 px-2 py-1 rounded text-xs font-medium
                          ${candidate.matchScore >= 80
                            ? 'bg-green-200 text-green-800'
                            : candidate.matchScore >= 50
                              ? 'bg-yellow-200 text-yellow-800'
                              : 'bg-red-200 text-red-800'}
                        `}
                      >
                        {candidate.matchScore}%
                      </div>

                      {/* 👤 Name, Title & Avatar */}
                      <div className="flex items-start justify-between mb-4">
                        <div className="flex items-center gap-4">
                          <Avatar className="h-12 w-12">
                            <AvatarImage 
                            src={candidate.photo_base64 ? `data:image/png;base64,${candidate.photo_base64}` : "/placeholder.svg"}
                            alt={candidate.name} 
                            />
                            <AvatarFallback>
                              {candidate.name
                                .split(" ")
                                .map((n) => n[0])
                                .join("")}
                            </AvatarFallback>
                          </Avatar>
                          <div>
                            <h3 className="text-xl font-semibold text-slate-900">
                              {candidate.name}
                            </h3>
                            <p className="text-sm text-slate-600">
                              {candidate.title || candidate.job_title || "No title listed"}
                            </p>
                          </div>
                        </div>
                      </div>

                      {/* 📞 Contact Info */}
                      <div className="text-sm text-slate-700 space-y-1 mb-4">
                        <p><strong>Email:</strong> {candidate.email || "Not provided"}</p>
                        <p><strong>Phone:</strong> {candidate.phone || candidate.phone_number || "Not provided"}</p>
                        <p><strong>LinkedIn:</strong> {candidate.linkedin ? (
                          <a
                            href={candidate.linkedin}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-blue-600 underline"
                          >
                            {candidate.linkedin}
                          </a>
                        ) : "Not available"}</p>
                      </div>

                      {/* 📄 Summary */}
                      {candidate.summary || candidate.profile_summary ? (
                        <p className="text-sm text-slate-700 mb-2 whitespace-pre-line">
                          {(candidate.summary || candidate.profile_summary).length > 500
                            ? (candidate.summary || candidate.profile_summary).slice(0, 500) + "..."
                            : candidate.summary || candidate.profile_summary}
                        </p>
                      ) : null}
                    </CardContent>
                  </Card>
                ))}
              </div>
            )}


          </TabsContent>

          <TabsContent value="upload" className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <FileText className="h-5 w-5" />
                  Upload Your CV
                </CardTitle>
                <CardDescription>Upload your CV in PDF format to be discovered by top recruiters</CardDescription>
              </CardHeader>
              <CardContent className="space-y-6">
                <div className="border-2 border-dashed border-slate-300 rounded-lg p-8 text-center hover:border-slate-400 transition-colors">
                  <div className="flex flex-col items-center gap-4">
                    <div className="p-4 bg-slate-100 rounded-full">
                      <Upload className="h-8 w-8 text-slate-600" />
                    </div>
                    <div>
                      <p className="text-lg font-medium text-slate-900 mb-1">Drop your CV here or click to browse</p>
                      <p className="text-sm text-slate-500">PDF files only, max 10MB</p>
                    </div>
                    <Input type="file" accept=".pdf" onChange={handleFileUpload} className="hidden" id="cv-upload" />
                    <Label htmlFor="cv-upload" className="cursor-pointer">
                      <Button asChild>
                        <span>Choose File</span>
                      </Button>
                    </Label>
                  </div>
                </div>

                {isUploading && (
                  <div className="space-y-2">
                    <div className="flex justify-between text-sm">
                      <span>Uploading...</span>
                      <span>{uploadProgress}%</span>
                    </div>
                    <Progress value={uploadProgress} className="w-full" />
                  </div>
                )}

                {uploadProgress === 100 && !isUploading && (
                  <div className="p-4 bg-green-50 border border-green-200 rounded-lg">
                    <p className="text-green-800 font-medium">✓ CV uploaded successfully!</p>
                    <p className="text-green-600 text-sm mt-1">
                      Your CV has been processed and is now searchable by recruiters.
                    </p>
                  </div>
                )}

                <div className="space-y-4">
                  <h3 className="text-lg font-semibold text-slate-900">Additional Information</h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="space-y-2">
                      <Label htmlFor="preferred-location">Preferred Location</Label>
                      <Input id="preferred-location" placeholder="e.g., San Francisco, Remote" />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="salary-expectation">Salary Expectation</Label>
                      <Input id="salary-expectation" placeholder="e.g., $120,000 - $150,000" />
                    </div>
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="availability">Availability</Label>
                    <Input id="availability" placeholder="e.g., Available immediately, 2 weeks notice" />
                  </div>
                </div>

                <Button className="w-full" disabled={uploadProgress !== 100}>
                  Complete Profile Setup
                </Button>
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </div>
  )
}
