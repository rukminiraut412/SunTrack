const RAW_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';
const API_BASE_URL = RAW_BASE_URL.replace(/\/+$/, '');
const DEFAULT_TIMEOUT_MS = 45000;
const UPLOAD_TIMEOUT_MS = 60000;

export class ApiError extends Error {
  constructor(message, { status = 0, code = 'API_ERROR', details = null } = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

function extractErrorMessage(payload, status) {
  if (payload && typeof payload === 'object') {
    if (typeof payload.detail === 'string' && payload.detail.trim()) {
      return payload.detail.trim();
    }
    if (Array.isArray(payload.detail) && payload.detail.length > 0) {
      const first = payload.detail[0];
      if (first && typeof first.msg === 'string') {
        return first.msg.replace(/^Value error,\s*/i, '');
      }
    }
    if (typeof payload.message === 'string' && payload.message.trim()) {
      return payload.message.trim();
    }
  }

  if (status === 401) {
    return 'Authentication failed or your session has expired. Please sign in again.';
  }
  if (status === 403) {
    return 'You do not have permission to access this resource.';
  }
  if (status === 404) {
    return 'Requested resource was not found.';
  }
  if (status === 409) {
    return 'This record already exists.';
  }
  if (status >= 500) {
    return 'A server error occurred. Please try again shortly.';
  }
  return `Request failed with status ${status}.`;
}

export async function apiRequest(
  path,
  { method = 'GET', body, token, timeoutMs = DEFAULT_TIMEOUT_MS } = {}
) {
  if (!API_BASE_URL) {
    throw new ApiError(
      'API base URL is not configured (VITE_API_BASE_URL).',
      { code: 'CONFIG_ERROR' }
    );
  }

  const controller = new AbortController();
  const timerId = setTimeout(() => controller.abort(), timeoutMs);

  const isFormData =
    typeof FormData !== 'undefined' && body instanceof FormData;

  const headers = {
    Accept: 'application/json',
  };
  if (body !== undefined && !isFormData) {
    headers['Content-Type'] = 'application/json';
  }
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      body:
        body === undefined
          ? undefined
          : isFormData
            ? body
            : JSON.stringify(body),
      signal: controller.signal,
    });

    const contentType = response.headers.get('content-type') || '';
    let parsed = null;
    if (contentType.includes('application/json')) {
      parsed = await response.json().catch(() => null);
    }

    if (!response.ok) {
      const code =
        response.status === 401
          ? 'UNAUTHORIZED'
          : response.status === 403
            ? 'FORBIDDEN'
            : 'HTTP_ERROR';
      throw new ApiError(extractErrorMessage(parsed, response.status), {
        status: response.status,
        code,
        details: parsed,
      });
    }

    return parsed;
  } catch (err) {
    if (err instanceof ApiError) {
      throw err;
    }
    if (err && err.name === 'AbortError') {
      throw new ApiError(
        'Request timed out. The backend server may be waking up from sleep — please wait a moment and try again.',
        {
          code: 'TIMEOUT',
        }
      );
    }
    throw new ApiError(
      'Unable to reach the SunTrack backend server. Please verify the API is running.',
      { code: 'NETWORK_ERROR' }
    );
  } finally {
    clearTimeout(timerId);
  }
}

export const authApi = {
  registerCompany(payload) {
    return apiRequest('/api/auth/company/register', {
      method: 'POST',
      body: payload,
    });
  },
  loginCompany(payload) {
    return apiRequest('/api/auth/company/login', {
      method: 'POST',
      body: payload,
    });
  },
  getCompanyMe(token) {
    return apiRequest('/api/auth/me', {
      method: 'GET',
      token,
    });
  },
  accessCustomerByToken(accessToken) {
    return apiRequest('/api/auth/customer/access', {
      method: 'POST',
      body: { access_token: accessToken },
    });
  },
  loginCustomer(payload) {
    return apiRequest('/api/auth/customer/login', {
      method: 'POST',
      body: payload,
    });
  },
  getCustomerMe(token) {
    return apiRequest('/api/auth/customer/me', {
      method: 'GET',
      token,
    });
  },
  verifyCustomer(token) {
    return apiRequest('/api/auth/customer/verify', {
      method: 'GET',
      token,
    });
  },
};

export function resolveApiAssetUrl(assetPath) {
  if (!assetPath) return '';
  if (
    assetPath.startsWith('http://') ||
    assetPath.startsWith('https://') ||
    assetPath.startsWith('data:') ||
    assetPath.startsWith('blob:')
  ) {
    return assetPath;
  }
  const normalizedPath = assetPath.startsWith('/') ? assetPath : `/${assetPath}`;
  return API_BASE_URL ? `${API_BASE_URL}${normalizedPath}` : normalizedPath;
}

export async function fetchAuthenticatedBlobUrl(token, assetPath, signal) {
  const url = resolveApiAssetUrl(assetPath);
  if (!url) return '';
  const response = await fetch(url, {
    method: 'GET',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    signal,
  });
  if (!response.ok) {
    throw new ApiError(`Failed to load file (${response.status})`, {
      status: response.status,
    });
  }
  const blob = await response.blob();
  return URL.createObjectURL(blob);
}

export function mapPublicCompany(apiCompany) {
  if (!apiCompany) return null;
  const services = Array.isArray(apiCompany.services) ? apiCompany.services : [];
  const installationTypes =
    Array.isArray(apiCompany.installation_types) &&
    apiCompany.installation_types.length > 0
      ? apiCompany.installation_types
      : services.map((s) => `${s} Solar Systems`);

  return {
    id: apiCompany.id,
    profile: {
      name: apiCompany.name,
      location: apiCompany.location || 'India',
      email: apiCompany.email || '',
      contact: apiCompany.contact || '',
      address: apiCompany.address || '',
      shortDescription: apiCompany.short_description || '',
      about: apiCompany.about || apiCompany.short_description || '',
      services,
      installationTypes,
      logo: resolveApiAssetUrl(apiCompany.logo_url || ''),
    },
  };
}

export function mapCompanyEnquiry(apiEnquiry) {
  if (!apiEnquiry) return null;
  return {
    id: apiEnquiry.id,
    companyId: apiEnquiry.company_id,
    customerId: apiEnquiry.customer_id || '',
    customerName:
      apiEnquiry.customer?.name || apiEnquiry.customer_name || 'Unknown Customer',
    customerContact:
      apiEnquiry.customer?.contact || apiEnquiry.customer_contact || '—',
    customerEmail:
      apiEnquiry.customer?.email || apiEnquiry.customer_email || '',
    solarRequirement: apiEnquiry.solar_requirement,
    systemCapacity: apiEnquiry.system_capacity,
    siteLocation: apiEnquiry.site_location,
    siteAddress: apiEnquiry.site_address,
    monthlyBill: apiEnquiry.monthly_bill ?? null,
    enquiryDate: apiEnquiry.enquiry_date,
    status: apiEnquiry.status,
    notes: apiEnquiry.notes || '',
    photos: Array.isArray(apiEnquiry.photos)
      ? apiEnquiry.photos.map((src) => resolveApiAssetUrl(src))
      : [],
    siteVisit: apiEnquiry.site_visit || null,
    source: apiEnquiry.source || 'Public Website',
    customer: apiEnquiry.customer || null,
    fromBackend: true,
  };
}

export function mapSiteVisit(apiVisit) {
  if (!apiVisit) return null;
  return {
    id: apiVisit.id,
    companyId: apiVisit.company_id,
    companyName: apiVisit.company_name || 'Solar Company',
    customerId: apiVisit.customer_id,
    customerName: apiVisit.customer_name || 'Customer',
    customerContact: apiVisit.customer_contact || '',
    enquiryId: apiVisit.enquiry_id || '',
    assignedEmployeeId: apiVisit.assigned_employee_id || '',
    assignedEmployeeName: apiVisit.assigned_employee_name || '',
    visitDate: apiVisit.visit_date,
    visitTime: apiVisit.visit_time,
    location: apiVisit.location || '',
    address: apiVisit.address || '',
    status: apiVisit.status || 'Scheduled',
    notes: apiVisit.notes || '',
    outcomeNotes: apiVisit.outcome_notes || '',
    cancellationReason: apiVisit.cancellation_reason || '',
    history: Array.isArray(apiVisit.history) ? apiVisit.history : [],
    completedAt: apiVisit.completed_at || null,
    createdAt: apiVisit.created_at,
    updatedAt: apiVisit.updated_at,
  };
}

export function mapCustomer(apiCust) {
  if (!apiCust) return null;
  return {
    id: apiCust.id,
    companyId: apiCust.company_id,
    name: apiCust.name || '',
    contact: apiCust.contact || '',
    email: apiCust.email || '',
    address: apiCust.address || '',
    location: apiCust.location || '',
    createdDate: apiCust.created_date || '',
    isActive: apiCust.is_active !== false,
    enquiryCount: Number(apiCust.enquiry_count || 0),
    enquiries: Array.isArray(apiCust.enquiries)
      ? apiCust.enquiries.map((e) => ({
          id: e.id,
          solarRequirement: e.solar_requirement,
          systemCapacity: e.system_capacity,
          siteLocation: e.site_location,
          siteAddress: e.site_address,
          monthlyBill: e.monthly_bill ?? null,
          enquiryDate: e.enquiry_date,
          status: e.status,
          source: e.source || '',
        }))
      : [],
    quotationCount: Number(apiCust.quotation_count || 0),
    projectCount: Number(apiCust.project_count || 0),
    createdAt: apiCust.created_at,
    updatedAt: apiCust.updated_at,
  };
}

export function mapQuotation(apiQuote) {
  if (!apiQuote) return null;
  return {
    id: apiQuote.id,
    quotationNumber: apiQuote.quotation_number || apiQuote.id,
    companyId: apiQuote.company_id,
    customerId: apiQuote.customer_id,
    customerName: apiQuote.customer_name || 'Customer',
    customerEmail: apiQuote.customer_email || '',
    customerContact: apiQuote.customer_contact || '',
    enquiryId: apiQuote.enquiry_id || '',
    version: Number(apiQuote.version || 1),
    systemCapacity: Number(apiQuote.system_capacity || 0),
    panelBrand: apiQuote.panel_brand || '',
    panelCount: Number(apiQuote.panel_count || 0),
    panelWattage: Number(apiQuote.panel_wattage || 0),
    inverterBrand: apiQuote.inverter_brand || '',
    inverterCapacity: Number(apiQuote.inverter_capacity || 0),
    batteryDetails: apiQuote.battery_details || '',
    lineItems: Array.isArray(apiQuote.line_items)
      ? apiQuote.line_items.map((item) => ({
          itemType: item.item_type || 'Product',
          name: item.name || '',
          description: item.description || '',
          quantity: Number(item.quantity || 1),
          unitPrice: Number(item.unit_price || 0),
          lineTotal: Number(item.line_total || 0),
        }))
      : [],
    structureCost: Number(apiQuote.structure_cost || 0),
    additionalCharges: Number(apiQuote.additional_charges || 0),
    subtotal: Number(apiQuote.subtotal || 0),
    taxRate: Number(apiQuote.tax_rate || 0),
    taxAmount: Number(apiQuote.tax_amount || 0),
    discount: Number(apiQuote.discount || 0),
    totalCost: Number(apiQuote.total_cost || 0),
    finalAmount: Number(apiQuote.final_amount ?? apiQuote.total_cost ?? 0),
    quotationDate: apiQuote.quotation_date || '',
    validUntil: apiQuote.valid_until || '',
    terms: apiQuote.terms || '',
    status: apiQuote.status || 'Draft',
    sentAt: apiQuote.sent_at || null,
    respondedAt: apiQuote.responded_at || null,
    customerResponseNote: apiQuote.customer_response_note || '',
    createdAt: apiQuote.created_at,
    updatedAt: apiQuote.updated_at,
  };
}

export function mapPaymentTransaction(apiTx) {
  if (!apiTx) return null;
  return {
    id: apiTx.id,
    companyId: apiTx.company_id,
    customerId: apiTx.customer_id,
    paymentId: apiTx.payment_id,
    amount: Number(apiTx.amount || 0),
    paymentDate: apiTx.payment_date || '',
    paymentMethod: apiTx.payment_method || '',
    transactionRef: apiTx.transaction_ref || '',
    verificationStatus: apiTx.verification_status || '',
    isDemo: Boolean(apiTx.is_demo),
    proofImage: resolveApiAssetUrl(apiTx.proof_image_url || ''),
    rejectionReason: apiTx.rejection_reason || '',
    notes: apiTx.notes || '',
    createdAt: apiTx.created_at,
  };
}

export function mapPayment(apiPay) {
  if (!apiPay) return null;
  return {
    id: apiPay.id,
    companyId: apiPay.company_id,
    customerId: apiPay.customer_id,
    customerName: apiPay.customer_name || 'Customer',
    customerContact: apiPay.customer_contact || '',
    projectId: apiPay.project_id || '',
    projectName: apiPay.project_name || '',
    quotationId: apiPay.quotation_id || '',
    quotationNumber: apiPay.quotation_number || '',
    description: apiPay.description || '',
    installmentType: apiPay.installment_type || 'Custom',
    amount: Number(apiPay.amount || 0),
    paidAmount: Number(apiPay.paid_amount || 0),
    submittedAmount: Number(apiPay.submitted_amount || 0),
    remainingAmount: Number(apiPay.remaining_amount ?? 0),
    refundedAmount: Number(apiPay.refunded_amount || 0),
    paymentMode: apiPay.payment_mode || 'Manual',
    paymentMethod: apiPay.payment_method || 'Pending Selection',
    dueDate: apiPay.due_date || '',
    status: apiPay.status || 'Pending',
    effectiveStatus: apiPay.effective_status || apiPay.status || 'Pending',
    instructions: apiPay.instructions || '',
    transactionRef: apiPay.transaction_ref || '',
    paymentDate: apiPay.payment_date || '',
    proofImage: resolveApiAssetUrl(apiPay.proof_image_url || ''),
    rejectionReason: apiPay.rejection_reason || '',
    internalNotes: apiPay.internal_notes || '',
    receiptNumber: apiPay.receipt_number || '',
    refundReason: apiPay.refund_reason || '',
    isDemo: Boolean(apiPay.is_demo),
    transactions: Array.isArray(apiPay.transactions)
      ? apiPay.transactions.map(mapPaymentTransaction)
      : [],
    createdAt: apiPay.created_at,
    updatedAt: apiPay.updated_at,
  };
}

export function mapPaymentSettings(apiSettings) {
  if (!apiSettings) return null;
  return {
    id: apiSettings.id,
    companyId: apiSettings.company_id,
    upiId: apiSettings.upi_id || '',
    accountHolderName: apiSettings.account_holder_name || '',
    bankName: apiSettings.bank_name || '',
    accountNumber: apiSettings.account_number || '',
    ifscCode: apiSettings.ifsc_code || '',
    instructions: apiSettings.instructions || '',
    updatedAt: apiSettings.updated_at,
  };
}

export function mapCompanySettingsProfile(apiProfile) {
  if (!apiProfile) return null;
  return {
    id: apiProfile.id,
    name: apiProfile.name || '',
    location: apiProfile.location || '',
    email: apiProfile.email || '',
    contact: apiProfile.contact || '',
    address: apiProfile.address || '',
    shortDescription: apiProfile.short_description || '',
    about: apiProfile.about || '',
    services: Array.isArray(apiProfile.services) ? apiProfile.services : [],
    installationTypes: Array.isArray(apiProfile.installation_types)
      ? apiProfile.installation_types
      : [],
    logo: resolveApiAssetUrl(apiProfile.logo_url || ''),
    isActive: apiProfile.is_active !== false,
    updatedAt: apiProfile.updated_at,
  };
}

export function mapProject(apiProj) {
  if (!apiProj) return null;
  return {
    id: apiProj.id,
    companyId: apiProj.company_id,
    customerId: apiProj.customer_id,
    customerName: apiProj.customer_name || 'Customer',
    quotationId: apiProj.quotation_id || '',
    quotationNumber: apiProj.quotation_number || '',
    name: apiProj.name,
    systemCapacity: apiProj.system_capacity,
    startDate: apiProj.start_date,
    expectedCompletion: apiProj.expected_completion,
    actualCompletionDate: apiProj.actual_completion_date || null,
    description: apiProj.description || '',
    siteLocation: apiProj.site_location || '',
    installationAddress: apiProj.installation_address || '',
    netMeteringStatus: apiProj.net_metering_status || 'Pending',
    status: apiProj.status || 'Pending',
    progressPercentage: Number(apiProj.progress_percentage || 0),
    assignedEmployeeId: apiProj.assigned_employee_id || '',
    assignedEmployeeName: apiProj.assigned_employee_name || '',
    assignedEmployeeIds: Array.isArray(apiProj.assigned_employee_ids)
      ? apiProj.assigned_employee_ids
      : [],
    milestones: Array.isArray(apiProj.milestones)
      ? apiProj.milestones.map((m) => ({
          id: m.id,
          label: m.title || m.label || '',
          title: m.title || m.label || '',
          completed: Boolean(m.completed),
          completedAt: m.completed_at || null,
        }))
      : [],
    progressUpdates: Array.isArray(apiProj.progress_updates)
      ? apiProj.progress_updates.map((u) => ({
          id: u.id,
          title: u.title || '',
          message: u.message || u.description || u.title || '',
          createdAt: u.date || u.created_at || '',
          attachments: Array.isArray(u.attachments)
            ? u.attachments.map((src) => resolveApiAssetUrl(src))
            : [],
        }))
      : [],
    createdAt: apiProj.created_at,
    updatedAt: apiProj.updated_at,
  };
}

export function mapEmployee(apiEmp) {
  if (!apiEmp) return null;
  return {
    id: apiEmp.id,
    companyId: apiEmp.company_id,
    name: apiEmp.name,
    email: apiEmp.email,
    contact: apiEmp.contact,
    role: apiEmp.role,
    assignedProjects: Array.isArray(apiEmp.assigned_projects)
      ? apiEmp.assigned_projects
      : [],
    status: apiEmp.status || 'Active',
    assignedEnquiryCount: Number(apiEmp.assigned_enquiry_count || 0),
    assignedEnquiries: Array.isArray(apiEmp.assigned_enquiries)
      ? apiEmp.assigned_enquiries
      : [],
    createdAt: apiEmp.created_at,
    updatedAt: apiEmp.updated_at,
  };
}

export function mapNotification(apiNotif) {
  if (!apiNotif) return null;
  return {
    id: apiNotif.id,
    companyId: apiNotif.company_id,
    customerId: apiNotif.customer_id || '',
    audience: apiNotif.audience || 'customer',
    category: apiNotif.category || 'General',
    title: apiNotif.title || '',
    message: apiNotif.message || '',
    read: Boolean(apiNotif.is_read),
    entityType: apiNotif.entity_type || '',
    entityId: apiNotif.entity_id || '',
    createdAt: apiNotif.created_at,
  };
}

export const publicApi = {
  getCompanies({ search, location, service } = {}) {
    const params = new URLSearchParams();
    if (search && search.trim()) params.set('search', search.trim());
    if (location && location !== 'All') params.set('location', location);
    if (service && service !== 'All') params.set('service', service);
    const qs = params.toString();
    return apiRequest(`/api/public/companies${qs ? `?${qs}` : ''}`, {
      method: 'GET',
    });
  },
  getCompany(companyId) {
    return apiRequest(`/api/public/companies/${encodeURIComponent(companyId)}`, {
      method: 'GET',
    });
  },
  submitEnquiry(formData) {
    return apiRequest('/api/public/enquiries', {
      method: 'POST',
      body: formData,
      timeoutMs: UPLOAD_TIMEOUT_MS,
    });
  },
};

export const companyEnquiryApi = {
  listEnquiries(token, { search, status } = {}) {
    const params = new URLSearchParams();
    if (search && search.trim()) params.set('search', search.trim());
    if (status && status !== 'All') params.set('status', status);
    const qs = params.toString();
    return apiRequest(`/api/company/enquiries${qs ? `?${qs}` : ''}`, {
      method: 'GET',
      token,
    });
  },
  getEnquiry(token, enquiryId) {
    return apiRequest(`/api/company/enquiries/${encodeURIComponent(enquiryId)}`, {
      method: 'GET',
      token,
    });
  },
  updateStatus(token, enquiryId, status) {
    return apiRequest(
      `/api/company/enquiries/${encodeURIComponent(enquiryId)}/status`,
      {
        method: 'PATCH',
        body: { status },
        token,
      }
    );
  },
};

export const companyCustomerApi = {
  listCustomers(token, { search, location, includeInactive = false } = {}) {
    const params = new URLSearchParams();
    if (search && search.trim()) params.set('search', search.trim());
    if (location && location !== 'All') params.set('location', location);
    if (includeInactive) params.set('include_inactive', 'true');
    const qs = params.toString();
    return apiRequest(`/api/company/customers${qs ? `?${qs}` : ''}`, {
      method: 'GET',
      token,
    });
  },
  getCustomer(token, customerId) {
    return apiRequest(`/api/company/customers/${encodeURIComponent(customerId)}`, {
      method: 'GET',
      token,
    });
  },
  createCustomer(token, payload) {
    return apiRequest('/api/company/customers', {
      method: 'POST',
      body: payload,
      token,
    });
  },
  updateCustomer(token, customerId, payload) {
    return apiRequest(`/api/company/customers/${encodeURIComponent(customerId)}`, {
      method: 'PATCH',
      body: payload,
      token,
    });
  },
  deactivateCustomer(token, customerId) {
    return apiRequest(
      `/api/company/customers/${encodeURIComponent(customerId)}/deactivate`,
      {
        method: 'PATCH',
        token,
      }
    );
  },
  activateCustomer(token, customerId) {
    return apiRequest(
      `/api/company/customers/${encodeURIComponent(customerId)}/activate`,
      {
        method: 'PATCH',
        token,
      }
    );
  },
  getCustomerEnquiries(token, customerId) {
    return apiRequest(
      `/api/company/customers/${encodeURIComponent(customerId)}/enquiries`,
      {
        method: 'GET',
        token,
      }
    );
  },
};

export const companyEmployeeApi = {
  listEmployees(token, { search, status, role } = {}) {
    const params = new URLSearchParams();
    if (search && search.trim()) params.set('search', search.trim());
    if (status && status !== 'All') params.set('status', status);
    if (role && role !== 'All') params.set('role', role);
    const qs = params.toString();
    return apiRequest(`/api/company/employees${qs ? `?${qs}` : ''}`, {
      method: 'GET',
      token,
    });
  },
  getEmployee(token, employeeId) {
    return apiRequest(
      `/api/company/employees/${encodeURIComponent(employeeId)}`,
      {
        method: 'GET',
        token,
      }
    );
  },
  createEmployee(token, payload) {
    return apiRequest('/api/company/employees', {
      method: 'POST',
      body: payload,
      token,
    });
  },
  updateEmployee(token, employeeId, payload) {
    return apiRequest(
      `/api/company/employees/${encodeURIComponent(employeeId)}`,
      {
        method: 'PATCH',
        body: payload,
        token,
      }
    );
  },
  deactivateEmployee(token, employeeId) {
    return apiRequest(
      `/api/company/employees/${encodeURIComponent(employeeId)}/deactivate`,
      {
        method: 'PATCH',
        token,
      }
    );
  },
  activateEmployee(token, employeeId) {
    return apiRequest(
      `/api/company/employees/${encodeURIComponent(employeeId)}/activate`,
      {
        method: 'PATCH',
        token,
      }
    );
  },
};

export const companySiteVisitApi = {
  listVisits(token, { search, status, customerId, enquiryId, employeeId } = {}) {
    const params = new URLSearchParams();
    if (search && search.trim()) params.set('search', search.trim());
    if (status && status !== 'All') params.set('status', status);
    if (customerId) params.set('customer_id', customerId);
    if (enquiryId) params.set('enquiry_id', enquiryId);
    if (employeeId) params.set('employee_id', employeeId);
    const qs = params.toString();
    return apiRequest(`/api/company/site-visits${qs ? `?${qs}` : ''}`, {
      method: 'GET',
      token,
    });
  },
  getVisit(token, visitId) {
    return apiRequest(
      `/api/company/site-visits/${encodeURIComponent(visitId)}`,
      {
        method: 'GET',
        token,
      }
    );
  },
  scheduleVisit(token, payload) {
    return apiRequest('/api/company/site-visits', {
      method: 'POST',
      body: payload,
      token,
    });
  },
  rescheduleVisit(token, visitId, payload) {
    return apiRequest(
      `/api/company/site-visits/${encodeURIComponent(visitId)}/reschedule`,
      {
        method: 'PATCH',
        body: payload,
        token,
      }
    );
  },
  completeVisit(token, visitId, payload) {
    return apiRequest(
      `/api/company/site-visits/${encodeURIComponent(visitId)}/complete`,
      {
        method: 'PATCH',
        body: payload,
        token,
      }
    );
  },
  cancelVisit(token, visitId, payload) {
    return apiRequest(
      `/api/company/site-visits/${encodeURIComponent(visitId)}/cancel`,
      {
        method: 'PATCH',
        body: payload,
        token,
      }
    );
  },
  assignEmployee(token, visitId, employeeId) {
    return apiRequest(
      `/api/company/site-visits/${encodeURIComponent(visitId)}/assign-employee`,
      {
        method: 'PATCH',
        body: { employee_id: employeeId || null },
        token,
      }
    );
  },
};

export const companyQuotationApi = {
  listQuotations(token, { search, status, customerId } = {}) {
    const params = new URLSearchParams();
    if (search && search.trim()) params.set('search', search.trim());
    if (status && status !== 'All') params.set('status', status);
    if (customerId) params.set('customer_id', customerId);
    const qs = params.toString();
    return apiRequest(`/api/company/quotations${qs ? `?${qs}` : ''}`, {
      method: 'GET',
      token,
    });
  },
  getQuotation(token, quotationId) {
    return apiRequest(
      `/api/company/quotations/${encodeURIComponent(quotationId)}`,
      {
        method: 'GET',
        token,
      }
    );
  },
  createQuotation(token, payload) {
    return apiRequest('/api/company/quotations', {
      method: 'POST',
      body: payload,
      token,
    });
  },
  updateQuotation(token, quotationId, payload) {
    return apiRequest(
      `/api/company/quotations/${encodeURIComponent(quotationId)}`,
      {
        method: 'PATCH',
        body: payload,
        token,
      }
    );
  },
  listVersions(token, quotationId) {
    return apiRequest(
      `/api/company/quotations/${encodeURIComponent(quotationId)}/versions`,
      {
        method: 'GET',
        token,
      }
    );
  },
  sendQuotation(token, quotationId) {
    return apiRequest(
      `/api/company/quotations/${encodeURIComponent(quotationId)}/send`,
      {
        method: 'POST',
        token,
      }
    );
  },
};

export const companyPaymentApi = {
  getOverview(token) {
    return apiRequest('/api/company/payments/overview', {
      method: 'GET',
      token,
    });
  },
  getGatewayStatus(token) {
    return apiRequest('/api/company/payments/gateway/status', {
      method: 'GET',
      token,
    });
  },
  listPayments(token, { search, status, customerId, projectId, quotationId, sortBy } = {}) {
    const params = new URLSearchParams();
    if (search && search.trim()) params.set('search', search.trim());
    if (status && status !== 'All') params.set('status', status);
    if (customerId) params.set('customer_id', customerId);
    if (projectId) params.set('project_id', projectId);
    if (quotationId) params.set('quotation_id', quotationId);
    if (sortBy) params.set('sort_by', sortBy);
    const qs = params.toString();
    return apiRequest(`/api/company/payments${qs ? `?${qs}` : ''}`, {
      method: 'GET',
      token,
    });
  },
  createPayment(token, payload) {
    return apiRequest('/api/company/payments', {
      method: 'POST',
      body: payload,
      token,
    });
  },
  getPayment(token, paymentId) {
    return apiRequest(`/api/company/payments/${encodeURIComponent(paymentId)}`, {
      method: 'GET',
      token,
    });
  },
  approvePayment(token, paymentId, payload) {
    return apiRequest(
      `/api/company/payments/${encodeURIComponent(paymentId)}/approve`,
      {
        method: 'PATCH',
        body: payload,
        token,
      }
    );
  },
  rejectPayment(token, paymentId, payload) {
    return apiRequest(
      `/api/company/payments/${encodeURIComponent(paymentId)}/reject`,
      {
        method: 'PATCH',
        body: payload,
        token,
      }
    );
  },
  refundPayment(token, paymentId, payload) {
    return apiRequest(
      `/api/company/payments/${encodeURIComponent(paymentId)}/refund`,
      {
        method: 'PATCH',
        body: payload,
        token,
      }
    );
  },
  updateStatus(token, paymentId, payload) {
    return apiRequest(
      `/api/company/payments/${encodeURIComponent(paymentId)}/status`,
      {
        method: 'PATCH',
        body: payload,
        token,
      }
    );
  },
  sendReminder(token, paymentId) {
    return apiRequest(
      `/api/company/payments/${encodeURIComponent(paymentId)}/remind`,
      {
        method: 'POST',
        token,
      }
    );
  },
  getReceipt(token, paymentId) {
    return apiRequest(
      `/api/company/payments/${encodeURIComponent(paymentId)}/receipt`,
      {
        method: 'GET',
        token,
      }
    );
  },
};

export const companyNotificationApi = {
  listNotifications(token, { unreadOnly = false, category, customerId } = {}) {
    const params = new URLSearchParams();
    if (unreadOnly) params.set('unread_only', 'true');
    if (category && category !== 'All') params.set('category', category);
    if (customerId) params.set('customer_id', customerId);
    const qs = params.toString();
    return apiRequest(`/api/company/notifications${qs ? `?${qs}` : ''}`, {
      method: 'GET',
      token,
    });
  },
  getUnreadCount(token) {
    return apiRequest('/api/company/notifications/unread-count', {
      method: 'GET',
      token,
    });
  },
  markRead(token, notificationId) {
    return apiRequest(
      `/api/company/notifications/${encodeURIComponent(notificationId)}/read`,
      {
        method: 'PATCH',
        token,
      }
    );
  },
  markAllRead(token) {
    return apiRequest('/api/company/notifications/read-all', {
      method: 'PATCH',
      token,
    });
  },
  announceToCustomer(token, payload) {
    return apiRequest('/api/company/notifications/announce', {
      method: 'POST',
      body: payload,
      token,
    });
  },
};

export const companySettingsApi = {
  getAllSettings(token) {
    return apiRequest('/api/company/settings', {
      method: 'GET',
      token,
    });
  },
  getProfile(token) {
    return apiRequest('/api/company/settings/profile', {
      method: 'GET',
      token,
    });
  },
  updateProfile(token, payload) {
    return apiRequest('/api/company/settings/profile', {
      method: 'PATCH',
      body: payload,
      token,
    });
  },
  uploadLogo(token, file) {
    const formData = new FormData();
    formData.append('logo', file);
    return apiRequest('/api/company/settings/logo', {
      method: 'POST',
      body: formData,
      token,
      timeoutMs: UPLOAD_TIMEOUT_MS,
    });
  },
  getPaymentSettings(token) {
    return apiRequest('/api/company/settings/payment', {
      method: 'GET',
      token,
    });
  },
  updatePaymentSettings(token, payload) {
    return apiRequest('/api/company/settings/payment', {
      method: 'PATCH',
      body: payload,
      token,
    });
  },
  getUserProfile(token) {
    return apiRequest('/api/company/settings/user', {
      method: 'GET',
      token,
    });
  },
  updateUserProfile(token, payload) {
    return apiRequest('/api/company/settings/user', {
      method: 'PATCH',
      body: payload,
      token,
    });
  },
  changePassword(token, payload) {
    return apiRequest('/api/company/settings/change-password', {
      method: 'POST',
      body: payload,
      token,
    });
  },
  getRazorpaySettings(token) {
    return apiRequest('/api/company/settings/razorpay', {
      method: 'GET',
      token,
    });
  },
  updateRazorpaySettings(token, payload) {
    return apiRequest('/api/company/settings/razorpay', {
      method: 'PATCH',
      body: payload,
      token,
    });
  },
};

export const companyProjectApi = {
  listProjects(token, { search, status, customerId, employeeId } = {}) {
    const params = new URLSearchParams();
    if (search && search.trim()) params.set('search', search.trim());
    if (status && status !== 'All') params.set('status', status);
    if (customerId) params.set('customer_id', customerId);
    if (employeeId) params.set('employee_id', employeeId);
    const qs = params.toString();
    return apiRequest(`/api/company/projects${qs ? `?${qs}` : ''}`, {
      method: 'GET',
      token,
    });
  },
  getProject(token, projectId) {
    return apiRequest(`/api/company/projects/${encodeURIComponent(projectId)}`, {
      method: 'GET',
      token,
    });
  },
  createProject(token, payload) {
    return apiRequest('/api/company/projects', {
      method: 'POST',
      body: payload,
      token,
    });
  },
  updateProject(token, projectId, payload) {
    return apiRequest(`/api/company/projects/${encodeURIComponent(projectId)}`, {
      method: 'PATCH',
      body: payload,
      token,
    });
  },
  assignEmployee(token, projectId, employeeId) {
    return apiRequest(
      `/api/company/projects/${encodeURIComponent(projectId)}/assign-employee`,
      {
        method: 'PATCH',
        body: { employee_id: employeeId || null },
        token,
      }
    );
  },
  addMilestone(token, projectId, title) {
    return apiRequest(
      `/api/company/projects/${encodeURIComponent(projectId)}/milestones`,
      {
        method: 'POST',
        body: { title },
        token,
      }
    );
  },
  toggleMilestone(token, projectId, milestoneId) {
    return apiRequest(
      `/api/company/projects/${encodeURIComponent(projectId)}/milestones/${encodeURIComponent(milestoneId)}`,
      {
        method: 'PATCH',
        token,
      }
    );
  },
  listUpdates(token, projectId) {
    return apiRequest(
      `/api/company/projects/${encodeURIComponent(projectId)}/updates`,
      {
        method: 'GET',
        token,
      }
    );
  },
  postUpdate(token, projectId, formData) {
    return apiRequest(
      `/api/company/projects/${encodeURIComponent(projectId)}/updates`,
      {
        method: 'POST',
        body: formData,
        token,
        timeoutMs: UPLOAD_TIMEOUT_MS,
      }
    );
  },
};

export const customerPortalApi = {
  getOverview(token) {
    return apiRequest('/api/customer/overview', {
      method: 'GET',
      token,
    });
  },
  getProfile(token) {
    return apiRequest('/api/customer/profile', {
      method: 'GET',
      token,
    });
  },
  sendContactMessage(token, payload) {
    return apiRequest('/api/customer/contact-message', {
      method: 'POST',
      body: payload,
      token,
    });
  },
  listEnquiries(token) {
    return apiRequest('/api/customer/enquiries', {
      method: 'GET',
      token,
    });
  },
  listSiteVisits(token) {
    return apiRequest('/api/customer/site-visits', {
      method: 'GET',
      token,
    });
  },
  getSiteVisit(token, visitId) {
    return apiRequest(
      `/api/customer/site-visits/${encodeURIComponent(visitId)}`,
      {
        method: 'GET',
        token,
      }
    );
  },
  listQuotations(token) {
    return apiRequest('/api/customer/quotations', {
      method: 'GET',
      token,
    });
  },
  getQuotation(token, quotationId) {
    return apiRequest(
      `/api/customer/quotations/${encodeURIComponent(quotationId)}`,
      {
        method: 'GET',
        token,
      }
    );
  },
  respondToQuotation(token, quotationId, payload) {
    return apiRequest(
      `/api/customer/quotations/${encodeURIComponent(quotationId)}/respond`,
      {
        method: 'POST',
        body: payload,
        token,
      }
    );
  },
  listProjects(token) {
    return apiRequest('/api/customer/projects', {
      method: 'GET',
      token,
    });
  },
  getProjectUpdates(token, projectId) {
    return apiRequest(
      `/api/customer/projects/${encodeURIComponent(projectId)}/updates`,
      {
        method: 'GET',
        token,
      }
    );
  },
  getPaymentInstructions(token) {
    return apiRequest('/api/customer/payment-instructions', {
      method: 'GET',
      token,
    });
  },
  getPaymentGatewayStatus(token) {
    return apiRequest('/api/customer/payments/gateway/status', {
      method: 'GET',
      token,
    });
  },
  getPaymentSummary(token) {
    return apiRequest('/api/customer/payments/summary', {
      method: 'GET',
      token,
    });
  },
  listPayments(token) {
    return apiRequest('/api/customer/payments', {
      method: 'GET',
      token,
    });
  },
  getPayment(token, paymentId) {
    return apiRequest(
      `/api/customer/payments/${encodeURIComponent(paymentId)}`,
      {
        method: 'GET',
        token,
      }
    );
  },
  submitManualPayment(token, paymentId, formData) {
    return apiRequest(
      `/api/customer/payments/${encodeURIComponent(paymentId)}/submit-proof`,
      {
        method: 'POST',
        body: formData,
        token,
        timeoutMs: UPLOAD_TIMEOUT_MS,
      }
    );
  },
  createRazorpayOrder(token, paymentId) {
    return apiRequest(
      `/api/customer/payments/${encodeURIComponent(paymentId)}/razorpay/order`,
      {
        method: 'POST',
        token,
      }
    );
  },
  verifyRazorpayPayment(token, paymentId, payload) {
    return apiRequest(
      `/api/customer/payments/${encodeURIComponent(paymentId)}/razorpay/verify`,
      {
        method: 'POST',
        body: payload,
        token,
      }
    );
  },
  getPaymentReceipt(token, paymentId) {
    return apiRequest(
      `/api/customer/payments/${encodeURIComponent(paymentId)}/receipt`,
      {
        method: 'GET',
        token,
      }
    );
  },
  listNotifications(token, { unreadOnly = false, category } = {}) {
    const params = new URLSearchParams();
    if (unreadOnly) params.set('unread_only', 'true');
    if (category && category !== 'All') params.set('category', category);
    const qs = params.toString();
    return apiRequest(`/api/customer/notifications${qs ? `?${qs}` : ''}`, {
      method: 'GET',
      token,
    });
  },
  getUnreadCount(token) {
    return apiRequest('/api/customer/notifications/unread-count', {
      method: 'GET',
      token,
    });
  },
  markNotificationRead(token, notificationId) {
    return apiRequest(
      `/api/customer/notifications/${encodeURIComponent(notificationId)}/read`,
      {
        method: 'PATCH',
        token,
      }
    );
  },
  markAllNotificationsRead(token) {
    return apiRequest('/api/customer/notifications/read-all', {
      method: 'PATCH',
      token,
    });
  },
};
