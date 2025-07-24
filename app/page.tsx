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
  score: number
  summary: string
}

export default function CVSemanticSearch() {
  const [uploadProgress, setUploadProgress] = useState(0)
  const [isUploading, setIsUploading] = useState(false)
  const [searchQuery, setSearchQuery] = useState("")
  const [searchResults, setSearchResults] = useState<SearchResult[]>([])
  const [isSearching, setIsSearching] = useState(false)
  
  useEffect(() => {
  const fetchCVs = async () => {
    try {
      const res = await fetch("http://localhost:8000/get_all_cvs")
      const data = await res.json()
      setSearchResults(data)
    } catch (err) {
      console.error("Error fetching CVs:", err)
    }
  }

  fetchCVs()
}, [])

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
  if (!searchQuery.trim()) return;

  setIsSearching(true);

  try {
    const response = await fetch("http://localhost:8000/query_match", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ job_description: searchQuery }),
    });

    if (!response.ok) {
      throw new Error("Failed to fetch candidates.");
    }

    const data = await response.json();
    console.log("🎯 Received search results:", data);

    // Normalize data from backend to match expected frontend format
    const formattedResults = data.map((candidate: any, index: number) => ({
      id: index + 1,
      name: candidate.name || "Unknown",
      title: candidate.title || "Unknown Title",
      location: candidate.location || "Remote",
      experience: candidate.experience || "N/A",
      skills: candidate.skills || [],
      matchScore: Math.round(candidate.match_score * 100) || 0,
      summary: candidate.summary || "No summary available.",
      avatar: "/placeholder.svg",
    }));

    setSearchResults(formattedResults);
  } catch (error) {
    console.error("❌ Search failed:", error);
    alert("An error occurred during search.");
  } finally {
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
                <h2 className="text-2xl font-semibold text-slate-900">Search Results ({searchResults.length})</h2>
                {searchResults.map((candidate) => (
                  <Card key={candidate.cv_id} className="hover:shadow-lg transition-shadow">
                    <CardContent className="p-6">
                      <div className="flex items-start justify-between mb-4">
                        <div className="flex items-center gap-4">
                          <Avatar className="h-12 w-12">
                            <AvatarImage src="/placeholder.svg" alt={candidate.name} />
                            <AvatarFallback>
                              {candidate.name
                                .split(" ")
                                .map((n) => n[0])
                                .join("")}
                            </AvatarFallback>
                          </Avatar>
                          <div>
                            <h3 className="text-xl font-semibold text-slate-900">{candidate.name}</h3>
                            <p className="text-sm text-slate-600">{candidate.title ?? "No title listed"}</p>
                            <p className="text-sm text-slate-500">{candidate.location ?? "Location not available"}</p>
                          </div>
                        </div>
                      </div>

                      {candidate.summary && (
                        <p className="text-sm text-slate-700 mb-4">
                          {candidate.summary.length > 160
                            ? candidate.summary.slice(0, 160) + "..."
                            : candidate.summary}
                        </p>
                      )}

                      {candidate.skills && candidate.skills.length > 0 && (
                        <div className="flex flex-wrap gap-2 mb-4">
                          {candidate.skills.map((skill: string, index: number) => (
                            <span
                              key={index}
                              className="px-2 py-1 text-xs bg-slate-100 text-slate-800 rounded-full"
                            >
                              {skill}
                            </span>
                          ))}
                        </div>
                      )}

                      <div className="flex gap-2">
                        <Button
                          size="sm"
                          className="flex items-center gap-1"
                          onClick={() => (window.location.href = `/profile/${candidate.cv_id}`)}
                        >
                          <Eye className="h-3 w-3" />
                          View Profile
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          className="flex items-center gap-1 bg-transparent"
                          onClick={() =>
                            window.open(`http://localhost:8000/download_cv/${candidate.cv_id}`, '_blank')
                          }
                        >
                          <Download className="h-3 w-3" />
                          Download CV
                        </Button>
                      </div>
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
