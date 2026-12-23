import { useCallback, useEffect, useMemo, useState } from 'react';
import { AppContext } from './useApp';
import {
  DEFAULT_PAYMENT_SETTINGS,
  DEFAULT_PROJECT_MILESTONES,
  INITIAL_COMPANIES,
} from '../data/sampleData';
import {
  generateAccessToken,
  generateNextId,
  getEffectivePaymentStatus,
  getTodayISO,
  isDateApproaching,
} from '../utils/formatters';
import {
  authApi,
  companyNotificationApi,
  customerPortalApi,
  resolveApiAssetUrl,
} from '../utils/apiClient';

const STORAGE_KEY = 'suntrack_prototype_state_v3';
const COMPANY_TOKEN_KEY = 'suntrack_company_jwt_v1';
const CUSTOMER_TOKEN_KEY = 'suntrack_customer_jwt_v1';

function readStoredToken(key) {
  try {
    return localStorage.getItem(key) || '';
  } catch {
    return '';
  }
}

function writeStoredToken(key, value) {
  try {
    if (value) {
      localStorage.setItem(key, value);
    } else {
      localStorage.removeItem(key);
    }
  } catch {
    // Ignore storage quota errors
  }
}

function buildWorkspaceCompany(backendCompany, backendAdminUser = null, existing = null) {
  const baseProfile = {
    name: backendCompany.name,
    location: backendCompany.location || 'India',
    email: backendCompany.email,
    contact: backendCompany.contact,
    address: backendCompany.address,
    shortDescription: backendCompany.short_description || '',
    about: backendCompany.about || backendCompany.short_description || '',
    services: Array.isArray(backendCompany.services)
      ? backendCompany.services
      : ['Residential', 'Commercial'],
    installationTypes: Array.isArray(backendCompany.installation_types) && backendCompany.installation_types.length > 0
      ? backendCompany.installation_types
      : Array.isArray(backendCompany.services)
        ? backendCompany.services.map((s) => `${s} Solar Systems`)
        : ['Residential Solar Systems'],
    logo: backendCompany.logo_url
      ? resolveApiAssetUrl(backendCompany.logo_url)
      : existing?.profile?.logo || '',
  };

  const baseUser = backendAdminUser
    ? {
        id: backendAdminUser.id,
        name: backendAdminUser.name,
        email: backendAdminUser.email,
        contact: backendAdminUser.contact,
        role: backendAdminUser.role || 'Company Owner',
      }
    : existing?.user || {
        name: backendCompany.name,
        email: backendCompany.email,
        contact: backendCompany.contact,
        role: 'Company Owner',
      };

  if (existing) {
    return {
      ...existing,
      profile: { ...existing.profile, ...baseProfile },
      user: baseUser,
    };
  }

  return {
    id: backendCompany.id,
    profile: baseProfile,
    user: baseUser,
    notifications: [
      {
        id: `welcome-${backendCompany.id}`,
        title: `Welcome to SunTrack, ${backendCompany.name}!`,
        time: 'Just now',
        unread: true,
      },
    ],
    customers: [],
    enquiries: [],
    quotations: [],
    projects: [],
    employees: backendAdminUser
      ? [
          {
            id: backendAdminUser.id,
            name: backendAdminUser.name,
            email: backendAdminUser.email,
            contact: backendAdminUser.contact,
            role: backendAdminUser.role || 'Company Owner',
            assignedProjects: [],
            status: 'Active',
          },
        ]
      : [],
    customerUpdates: [],
    paymentSettings: {
      ...DEFAULT_PAYMENT_SETTINGS,
      accountHolderName: backendCompany.name,
    },
    payments: [],
  };
}

function upsertCompanyList(companies, backendCompany, backendAdminUser = null) {
  const existing = companies.find((c) => c.id === backendCompany.id);
  const nextCompany = buildWorkspaceCompany(backendCompany, backendAdminUser, existing);
  if (existing) {
    return companies.map((c) => (c.id === backendCompany.id ? nextCompany : c));
  }
  return [nextCompany, ...companies];
}

function upsertCustomerIntoCompanies(companies, backendCompany, backendCustomer) {
  const updatedCompanies = upsertCompanyList(companies, backendCompany);
  return updatedCompanies.map((comp) => {
    if (comp.id !== backendCompany.id) return comp;
    const existingCust = (comp.customers || []).find(
      (cust) => cust.id === backendCustomer.id
    );
    const normalizedCust = {
      ...(existingCust || {}),
      id: backendCustomer.id,
      name: backendCustomer.name,
      contact: backendCustomer.contact,
      email: backendCustomer.email,
      address: backendCustomer.address,
      location: backendCustomer.location,
      createdDate: backendCustomer.created_date,
    };
    const customers = existingCust
      ? comp.customers.map((cust) =>
          cust.id === backendCustomer.id ? normalizedCust : cust
        )
      : [normalizedCust, ...(comp.customers || [])];
    return { ...comp, customers };
  });
}

function normalizeCompanies(companies) {
  return companies.map((c) => {
    const seed = INITIAL_COMPANIES.find((ic) => ic.id === c.id);
    return {
      ...c,
      paymentSettings:
        c.paymentSettings ||
        seed?.paymentSettings || {
          ...DEFAULT_PAYMENT_SETTINGS,
          accountHolderName: c.profile?.name || DEFAULT_PAYMENT_SETTINGS.accountHolderName,
        },
      payments: Array.isArray(c.payments)
        ? c.payments
        : seed?.payments || [],
      customerUpdates: Array.isArray(c.customerUpdates)
        ? c.customerUpdates
        : seed?.customerUpdates || [],
    };
  });
}

function loadInitialState() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && Array.isArray(parsed.companies) && parsed.companies.length > 0) {
        return {
          companies: normalizeCompanies(parsed.companies),
          activeCompanyId: parsed.activeCompanyId || parsed.companies[0].id,
        };
      }
    }
  } catch {
    // Fallback to initial sample data
  }
  return {
    companies: INITIAL_COMPANIES,
    activeCompanyId: INITIAL_COMPANIES[0].id,
  };
}

function buildCustomerUpdate({ customerId, category, title, message }) {
  return {
    id: `cu-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
    customerId,
    category,
    title,
    message,
    createdAt: new Date().toISOString(),
    read: false,
  };
}

export function AppProvider({ children }) {
  const [state, setState] = useState(loadInitialState);
  const [toasts, setToasts] = useState([]);

  // Strictly separated JWT auth sessions (verified with FastAPI backend, never trusted from demo data)
  const [companySession, setCompanySession] = useState(null);
  const [companyUnreadCount, setCompanyUnreadCount] = useState(0);
  const [companyAuthLoading, setCompanyAuthLoading] = useState(() =>
    Boolean(readStoredToken(COMPANY_TOKEN_KEY))
  );

  const [customerSessionAuth, setCustomerSessionAuth] = useState(null);
  const [customerUnreadCount, setCustomerUnreadCount] = useState(0);
  const [customerAuthLoading, setCustomerAuthLoading] = useState(() =>
    Boolean(readStoredToken(CUSTOMER_TOKEN_KEY))
  );

  const addToast = useCallback((message, type = 'success') => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3600);
  }, []);

  const dismissToast = (id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch {
      // Ignore storage quota errors in prototype
    }
  }, [state]);

  // Restore & verify saved Company Admin JWT session on startup/refresh
  useEffect(() => {
    const token = readStoredToken(COMPANY_TOKEN_KEY);
    if (!token) return;

    let cancelled = false;
    (async () => {
      try {
        const me = await authApi.getCompanyMe(token);
        if (cancelled) return;
        if (me?.role !== 'company_admin' || !me?.company?.id || !me?.user?.id) {
          throw new Error('Invalid company admin session');
        }
        setCompanySession({
          token,
          user: me.user,
          company: me.company,
        });
        setState((prev) => ({
          ...prev,
          companies: upsertCompanyList(prev.companies, me.company, me.user),
          activeCompanyId: me.company.id,
        }));
      } catch (err) {
        if (cancelled) return;
        writeStoredToken(COMPANY_TOKEN_KEY, '');
        setCompanySession(null);
        if (err?.status === 401 || err?.status === 403) {
          addToast('Company session expired or invalid. Please sign in again.', 'info');
        }
      } finally {
        if (!cancelled) {
          setCompanyAuthLoading(false);
        }
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [addToast]);

  // Restore & verify saved Customer JWT session on startup/refresh
  useEffect(() => {
    const token = readStoredToken(CUSTOMER_TOKEN_KEY);
    if (!token) return;

    let cancelled = false;
    (async () => {
      try {
        const verified = await authApi.verifyCustomer(token);
        if (!verified?.authenticated || verified?.role !== 'customer') {
          throw new Error('Invalid customer session');
        }
        const me = await authApi.getCustomerMe(token);
        if (cancelled) return;
        if (me?.role !== 'customer' || !me?.customer?.id || !me?.company?.id) {
          throw new Error('Invalid customer profile');
        }
        setCustomerSessionAuth({
          token,
          customer: me.customer,
          company: me.company,
        });
        setState((prev) => ({
          ...prev,
          companies: upsertCustomerIntoCompanies(
            prev.companies,
            me.company,
            me.customer
          ),
        }));
      } catch (err) {
        if (cancelled) return;
        writeStoredToken(CUSTOMER_TOKEN_KEY, '');
        setCustomerSessionAuth(null);
        if (err?.status === 401 || err?.status === 403) {
          addToast('Customer session expired or invalid. Please sign in again.', 'info');
        }
      } finally {
        if (!cancelled) {
          setCustomerAuthLoading(false);
        }
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [addToast]);

  const refreshCompanyUnreadCount = useCallback(async (overrideToken) => {
    const activeToken = overrideToken || companySession?.token;
    if (!activeToken) {
      setCompanyUnreadCount(0);
      return 0;
    }
    try {
      const res = await companyNotificationApi.getUnreadCount(activeToken);
      const count = Number(res?.unread_count || 0);
      setCompanyUnreadCount(count);
      return count;
    } catch {
      return 0;
    }
  }, [companySession?.token]);

  useEffect(() => {
    if (!companySession?.token) {
      return;
    }
    let active = true;
    companyNotificationApi
      .getUnreadCount(companySession.token)
      .then((res) => {
        if (active) setCompanyUnreadCount(Number(res?.unread_count || 0));
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [companySession?.token]);

  const syncCompanyWorkspace = useCallback((backendCompany, backendUser = null) => {
    if (!backendCompany?.id) return;
    setCompanySession((prev) =>
      prev
        ? {
            ...prev,
            company: { ...prev.company, ...backendCompany },
            user: backendUser ? { ...prev.user, ...backendUser } : prev.user,
          }
        : prev
    );
    setState((prev) => ({
      ...prev,
      companies: upsertCompanyList(prev.companies, backendCompany, backendUser),
    }));
  }, []);

  const refreshCustomerUnreadCount = useCallback(async (overrideToken) => {
    const activeToken = overrideToken || customerSessionAuth?.token;
    if (!activeToken) {
      setCustomerUnreadCount(0);
      return 0;
    }
    try {
      const res = await customerPortalApi.getUnreadCount(activeToken);
      const count = Number(res?.unread_count || 0);
      setCustomerUnreadCount(count);
      return count;
    } catch {
      return 0;
    }
  }, [customerSessionAuth?.token]);

  useEffect(() => {
    if (!customerSessionAuth?.token) {
      return;
    }
    let active = true;
    customerPortalApi
      .getUnreadCount(customerSessionAuth.token)
      .then((res) => {
        if (active) setCustomerUnreadCount(Number(res?.unread_count || 0));
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [customerSessionAuth?.token]);

  const activeCompany = useMemo(() => {
    return (
      state.companies.find((c) => c.id === state.activeCompanyId) ||
      state.companies[0]
    );
  }, [state.companies, state.activeCompanyId]);

  const customerAccount = useMemo(() => {
    if (!customerSessionAuth) return null;
    const workspaceCompany = state.companies.find(
      (c) => c.id === customerSessionAuth.company.id
    );
    const mergedCompany = workspaceCompany
      ? buildWorkspaceCompany(customerSessionAuth.company, null, workspaceCompany)
      : buildWorkspaceCompany(customerSessionAuth.company);
    const workspaceCustomer = (mergedCompany.customers || []).find(
      (cust) => cust.id === customerSessionAuth.customer.id
    );
    const mergedCustomer = {
      ...(workspaceCustomer || {}),
      id: customerSessionAuth.customer.id,
      name: customerSessionAuth.customer.name,
      contact: customerSessionAuth.customer.contact,
      email: customerSessionAuth.customer.email,
      address: customerSessionAuth.customer.address,
      location: customerSessionAuth.customer.location,
      createdDate: customerSessionAuth.customer.created_date,
    };
    return { company: mergedCompany, customer: mergedCustomer };
  }, [state.companies, customerSessionAuth]);

  const isAuthenticated = Boolean(
    companySession && companySession.token && companySession.user && companySession.company
  );

  const updateActiveCompany = (updater) => {
    setState((prev) => ({
      ...prev,
      companies: prev.companies.map((c) =>
        c.id === prev.activeCompanyId ? updater(c) : c
      ),
    }));
  };

  const switchCompany = (companyId) => {
    const target = state.companies.find((c) => c.id === companyId);
    if (!target) return;
    setState((prev) => ({ ...prev, activeCompanyId: companyId }));
    addToast(`Switched workspace to ${target.profile.name}`, 'info');
  };

  // Company Admin Auth (Real FastAPI JWT + /api/auth/me verification)
  const login = async (email, password) => {
    const res = await authApi.loginCompany({
      email: (email || '').trim(),
      password: password || '',
    });
    const me = await authApi.getCompanyMe(res.access_token);
    writeStoredToken(COMPANY_TOKEN_KEY, res.access_token);
    setCompanySession({
      token: res.access_token,
      user: me.user,
      company: me.company,
    });
    setState((prev) => ({
      ...prev,
      companies: upsertCompanyList(prev.companies, me.company, me.user),
      activeCompanyId: me.company.id,
    }));
    addToast(`Signed in to ${me.company.name}`);
    return me;
  };

  const logout = () => {
    writeStoredToken(COMPANY_TOKEN_KEY, '');
    setCompanySession(null);
    addToast('You have been logged out', 'info');
  };

  // Customer Portal Auth (Real FastAPI JWT + /api/auth/customer/me verification)
  const loginCustomerByToken = useCallback(async (accessToken) => {
    const clean = (accessToken || '').trim();
    if (!clean) {
      throw new Error('Customer access token is required.');
    }
    const res = await authApi.accessCustomerByToken(clean);
    const me = await authApi.getCustomerMe(res.access_token);
    writeStoredToken(CUSTOMER_TOKEN_KEY, res.access_token);
    setCustomerSessionAuth({
      token: res.access_token,
      customer: me.customer,
      company: me.company,
    });
    setState((prev) => ({
      ...prev,
      companies: upsertCustomerIntoCompanies(
        prev.companies,
        me.company,
        me.customer
      ),
    }));
    return { company: me.company, customer: me.customer };
  }, []);

  const loginCustomerByCredential = async (
    identifier,
    accessCode,
    companyId = undefined
  ) => {
    const res = await authApi.loginCustomer({
      identifier: (identifier || '').trim(),
      access_code: (accessCode || '').trim(),
      ...(companyId ? { company_id: companyId } : {}),
    });
    const me = await authApi.getCustomerMe(res.access_token);
    writeStoredToken(CUSTOMER_TOKEN_KEY, res.access_token);
    setCustomerSessionAuth({
      token: res.access_token,
      customer: me.customer,
      company: me.company,
    });
    setState((prev) => ({
      ...prev,
      companies: upsertCustomerIntoCompanies(
        prev.companies,
        me.company,
        me.customer
      ),
    }));
    addToast(`Welcome, ${me.customer.name}`);
    return { company: me.company, customer: me.customer };
  };

  const logoutCustomer = () => {
    writeStoredToken(CUSTOMER_TOKEN_KEY, '');
    setCustomerSessionAuth(null);
    setCustomerUnreadCount(0);
    addToast('Signed out of Customer Portal', 'info');
  };

  const registerCompany = async ({
    companyName,
    ownerName,
    email,
    contact,
    businessAddress,
    location,
    shortDescription,
    services,
    password,
  }) => {
    const chosenServices =
      Array.isArray(services) && services.length > 0
        ? services
        : ['Residential', 'Commercial'];

    const res = await authApi.registerCompany({
      company_name: companyName.trim(),
      owner_name: ownerName.trim(),
      email: email.trim(),
      phone_number: contact.trim(),
      password,
      business_address: (businessAddress || location || '').trim(),
      location: location?.trim() || undefined,
      short_description: (shortDescription || '').trim(),
      services: chosenServices,
    });
    const me = await authApi.getCompanyMe(res.access_token);
    writeStoredToken(COMPANY_TOKEN_KEY, res.access_token);
    setCompanySession({
      token: res.access_token,
      user: me.user,
      company: me.company,
    });
    setState((prev) => ({
      ...prev,
      companies: upsertCompanyList(prev.companies, me.company, me.user),
      activeCompanyId: me.company.id,
    }));
    addToast(`Workspace created for ${me.company.name}`);
    return me;
  };

  // Public Portal Enquiry Submission (connects public user -> company + customer portal)
  const submitPublicEnquiry = (companyId, enquiryData) => {
    const targetCompany = state.companies.find((c) => c.id === companyId);
    if (!targetCompany) return null;

    const cleanEmail = enquiryData.customerEmail.trim().toLowerCase();
    const cleanPhoneDigits = enquiryData.customerContact.replace(/\D/g, '');

    let existingCustomer = targetCompany.customers.find(
      (c) =>
        c.email.toLowerCase() === cleanEmail ||
        (cleanPhoneDigits.length >= 10 &&
          (c.contact || '').replace(/\D/g, '').endsWith(cleanPhoneDigits.slice(-10)))
    );

    let customerId;
    let accessToken;
    let newCustomerObj = null;

    if (existingCustomer) {
      customerId = existingCustomer.id;
      accessToken =
        existingCustomer.accessToken ||
        generateAccessToken(companyId, existingCustomer.id);
    } else {
      customerId = generateNextId(targetCompany.customers, 'CUST');
      accessToken = generateAccessToken(companyId, customerId);
      newCustomerObj = {
        id: customerId,
        accessToken,
        name: enquiryData.customerName.trim(),
        contact: enquiryData.customerContact.trim(),
        email: enquiryData.customerEmail.trim(),
        address: enquiryData.siteAddress.trim(),
        location: enquiryData.siteLocation.trim(),
        createdDate: getTodayISO(),
      };
    }

    const newEnquiryId = generateNextId(targetCompany.enquiries, 'ENQ');
    const newEnquiry = {
      id: newEnquiryId,
      customerId,
      customerName: enquiryData.customerName.trim(),
      customerContact: enquiryData.customerContact.trim(),
      customerEmail: enquiryData.customerEmail.trim(),
      solarRequirement: enquiryData.solarRequirement,
      systemCapacity: Number(enquiryData.systemCapacity),
      siteLocation: enquiryData.siteLocation.trim(),
      siteAddress: enquiryData.siteAddress.trim(),
      monthlyBill: enquiryData.monthlyBill ? Number(enquiryData.monthlyBill) : null,
      photos: enquiryData.photos || [],
      notes: enquiryData.notes.trim(),
      enquiryDate: getTodayISO(),
      status: 'New',
      source: 'Public Portal',
    };

    const adminNotif = {
      id: `pub-${Date.now()}`,
      title: `New public enquiry ${newEnquiryId} from ${newEnquiry.customerName} (${newEnquiry.systemCapacity} kW)`,
      time: 'Just now',
      unread: true,
    };

    const customerNotif = buildCustomerUpdate({
      customerId,
      category: 'Enquiry Update',
      title: `Enquiry ${newEnquiryId} Received`,
      message: `Thank you for submitting your ${newEnquiry.systemCapacity} kW ${newEnquiry.solarRequirement} solar enquiry to ${targetCompany.profile.name}.`,
    });

    setState((prev) => ({
      ...prev,
      companies: prev.companies.map((c) => {
        if (c.id !== companyId) return c;
        const updatedCustomers = newCustomerObj
          ? [newCustomerObj, ...c.customers]
          : c.customers.map((cust) =>
              cust.id === customerId ? { ...cust, accessToken } : cust
            );
        return {
          ...c,
          customers: updatedCustomers,
          enquiries: [newEnquiry, ...c.enquiries],
          notifications: [adminNotif, ...c.notifications],
          customerUpdates: [customerNotif, ...(c.customerUpdates || [])],
        };
      }),
    }));

    return {
      referenceId: newEnquiryId,
      companyId: targetCompany.id,
      companyName: targetCompany.profile.name,
      customerId,
      customerName: newEnquiry.customerName,
      accessToken,
    };
  };

  // Fallback helper if an enquiry had no customerId
  const createCustomerFromEnquiry = (enquiryId) => {
    const enquiry = activeCompany.enquiries.find((e) => e.id === enquiryId);
    if (!enquiry) return null;
    if (enquiry.customerId) return enquiry.customerId;

    const newCustomerId = generateNextId(activeCompany.customers, 'CUST');
    const accessToken = generateAccessToken(activeCompany.id, newCustomerId);
    const newCustomer = {
      id: newCustomerId,
      accessToken,
      name: enquiry.customerName || 'Walk-in Customer',
      contact: enquiry.customerContact || '',
      email: enquiry.customerEmail || '',
      address: enquiry.siteAddress || '',
      location: enquiry.siteLocation || '',
      createdDate: getTodayISO(),
    };

    updateActiveCompany((company) => ({
      ...company,
      customers: [newCustomer, ...company.customers],
      enquiries: company.enquiries.map((e) =>
        e.id === enquiryId ? { ...e, customerId: newCustomerId } : e
      ),
    }));

    addToast(`Customer record ${newCustomerId} created from enquiry`);
    return newCustomerId;
  };

  // Customers CRUD
  const saveCustomer = (customerData) => {
    if (customerData.id) {
      updateActiveCompany((company) => ({
        ...company,
        customers: company.customers.map((c) =>
          c.id === customerData.id ? { ...c, ...customerData } : c
        ),
      }));
      addToast('Customer updated successfully');
      return customerData.id;
    }
    const newId = generateNextId(activeCompany.customers, 'CUST');
    const accessToken = generateAccessToken(activeCompany.id, newId);
    const created = { ...customerData, id: newId, accessToken };
    updateActiveCompany((company) => ({
      ...company,
      customers: [created, ...company.customers],
    }));
    addToast('Customer added successfully');
    return newId;
  };

  const deleteCustomer = (customerId) => {
    updateActiveCompany((company) => ({
      ...company,
      customers: company.customers.filter((c) => c.id !== customerId),
    }));
    addToast('Customer deleted', 'info');
  };

  // Enquiries CRUD & Site Visits
  const saveEnquiry = (enquiryData) => {
    if (enquiryData.id) {
      const prevEnquiry = activeCompany.enquiries.find(
        (e) => e.id === enquiryData.id
      );
      const statusChanged =
        prevEnquiry && prevEnquiry.status !== enquiryData.status;

      updateActiveCompany((company) => {
        const nextUpdates =
          statusChanged && enquiryData.customerId
            ? [
                buildCustomerUpdate({
                  customerId: enquiryData.customerId,
                  category: 'Enquiry Update',
                  title: `Enquiry ${enquiryData.id} Status: ${enquiryData.status}`,
                  message: `Your enquiry status was updated from ${prevEnquiry.status} to ${enquiryData.status}.`,
                }),
                ...(company.customerUpdates || []),
              ]
            : company.customerUpdates || [];

        return {
          ...company,
          enquiries: company.enquiries.map((e) =>
            e.id === enquiryData.id ? { ...e, ...enquiryData } : e
          ),
          customerUpdates: nextUpdates,
        };
      });
      addToast('Enquiry updated successfully');
      return enquiryData.id;
    }

    const newId = generateNextId(activeCompany.enquiries, 'ENQ');
    const created = { ...enquiryData, id: newId };
    updateActiveCompany((company) => ({
      ...company,
      enquiries: [created, ...company.enquiries],
      customerUpdates: created.customerId
        ? [
            buildCustomerUpdate({
              customerId: created.customerId,
              category: 'Enquiry Update',
              title: `New Enquiry ${newId} Logged`,
              message: `Your ${created.systemCapacity} kW ${created.solarRequirement} enquiry has been recorded.`,
            }),
            ...(company.customerUpdates || []),
          ]
        : company.customerUpdates || [],
    }));
    addToast('New enquiry added');
    return newId;
  };

  const updateEnquiryStatus = (enquiryId, status) => {
    const enq = activeCompany.enquiries.find((e) => e.id === enquiryId);
    if (!enq || enq.status === status) return;

    updateActiveCompany((company) => ({
      ...company,
      enquiries: company.enquiries.map((e) =>
        e.id === enquiryId ? { ...e, status } : e
      ),
      customerUpdates: enq.customerId
        ? [
            buildCustomerUpdate({
              customerId: enq.customerId,
              category: 'Enquiry Update',
              title: `Enquiry ${enquiryId} Status: ${status}`,
              message: `${company.profile.name} updated your enquiry status to "${status}".`,
            }),
            ...(company.customerUpdates || []),
          ]
        : company.customerUpdates || [],
    }));
    addToast(`Enquiry status updated to ${status}`);
  };

  const updateEnquirySiteVisit = (enquiryId, siteVisit) => {
    const enq = activeCompany.enquiries.find((e) => e.id === enquiryId);
    if (!enq) return;

    updateActiveCompany((company) => ({
      ...company,
      enquiries: company.enquiries.map((e) =>
        e.id === enquiryId ? { ...e, siteVisit } : e
      ),
      customerUpdates: enq.customerId
        ? [
            buildCustomerUpdate({
              customerId: enq.customerId,
              category: 'Site Visit',
              title: `Site Visit Scheduled (${siteVisit.visitDate})`,
              message: `Engineer ${siteVisit.engineer || 'Team'} will visit your site on ${siteVisit.visitDate} at ${siteVisit.visitTime}.${
                siteVisit.notes ? ` Note: ${siteVisit.notes}` : ''
              }`,
            }),
            ...(company.customerUpdates || []),
          ]
        : company.customerUpdates || [],
    }));
    addToast('Site visit schedule saved & customer notified');
  };

  const deleteEnquiry = (enquiryId) => {
    updateActiveCompany((company) => ({
      ...company,
      enquiries: company.enquiries.filter((e) => e.id !== enquiryId),
    }));
    addToast('Enquiry deleted', 'info');
  };

  // Quotations CRUD & Sending
  const saveQuotation = (quotationData) => {
    if (quotationData.id) {
      const prev = activeCompany.quotations.find((q) => q.id === quotationData.id);
      const becameSent =
        quotationData.status === 'Sent' && prev?.status !== 'Sent';
      const statusChanged = prev && prev.status !== quotationData.status;

      updateActiveCompany((company) => {
        const shouldNotify = becameSent || statusChanged;
        const nextUpdates =
          shouldNotify && quotationData.customerId
            ? [
                buildCustomerUpdate({
                  customerId: quotationData.customerId,
                  category: 'Quotation Update',
                  title:
                    quotationData.status === 'Sent'
                      ? `Quotation ${quotationData.id} Sent`
                      : `Quotation ${quotationData.id} Updated (${quotationData.status})`,
                  message:
                    quotationData.status === 'Sent'
                      ? `Your ${quotationData.systemCapacity} kW solar quotation (${quotationData.id}) is ready to view and accept in your Customer Portal.`
                      : `Quotation ${quotationData.id} status changed to ${quotationData.status}.`,
                }),
                ...(company.customerUpdates || []),
              ]
            : company.customerUpdates || [];

        return {
          ...company,
          quotations: company.quotations.map((q) =>
            q.id === quotationData.id ? { ...q, ...quotationData } : q
          ),
          customerUpdates: nextUpdates,
        };
      });
      addToast('Quotation updated successfully');
      return quotationData.id;
    }

    const newId = generateNextId(activeCompany.quotations, 'QT');
    const created = { ...quotationData, id: newId };
    updateActiveCompany((company) => ({
      ...company,
      quotations: [created, ...company.quotations],
      customerUpdates:
        created.status === 'Sent' && created.customerId
          ? [
              buildCustomerUpdate({
                customerId: created.customerId,
                category: 'Quotation Update',
                title: `New Quotation ${newId} Received`,
                message: `${company.profile.name} sent you quotation ${newId} for a ${created.systemCapacity} kW solar system.`,
              }),
              ...(company.customerUpdates || []),
            ]
          : company.customerUpdates || [],
    }));
    addToast('Quotation created successfully');
    return newId;
  };

  const sendQuotationToCustomer = (quotationId) => {
    const qt = activeCompany.quotations.find((q) => q.id === quotationId);
    if (!qt) return;

    updateActiveCompany((company) => ({
      ...company,
      quotations: company.quotations.map((q) =>
        q.id === quotationId ? { ...q, status: 'Sent' } : q
      ),
      customerUpdates: qt.customerId
        ? [
            buildCustomerUpdate({
              customerId: qt.customerId,
              category: 'Quotation Update',
              title: `Quotation ${qt.id} Ready for Review`,
              message: `${company.profile.name} sent quotation ${qt.id} (${qt.systemCapacity} kW) to your Customer Portal.`,
            }),
            ...(company.customerUpdates || []),
          ]
        : company.customerUpdates || [],
    }));
    addToast(`Quotation ${quotationId} sent to customer`);
  };

  const deleteQuotation = (quotationId) => {
    updateActiveCompany((company) => ({
      ...company,
      quotations: company.quotations.filter((q) => q.id !== quotationId),
    }));
    addToast('Quotation deleted', 'info');
  };

  // Projects CRUD, Milestones, Progress Updates
  const saveProject = (projectData) => {
    if (projectData.id) {
      const prev = activeCompany.projects.find((p) => p.id === projectData.id);
      const statusChanged = prev && prev.status !== projectData.status;

      updateActiveCompany((company) => ({
        ...company,
        projects: company.projects.map((p) =>
          p.id === projectData.id ? { ...p, ...projectData } : p
        ),
        customerUpdates:
          statusChanged && projectData.customerId
            ? [
                buildCustomerUpdate({
                  customerId: projectData.customerId,
                  category: 'Project Update',
                  title: `Project ${projectData.id} Status: ${projectData.status}`,
                  message: `Project "${projectData.name}" status updated to ${projectData.status}.`,
                }),
                ...(company.customerUpdates || []),
              ]
            : company.customerUpdates || [],
      }));
      addToast('Project updated successfully');
      return projectData.id;
    }

    const newId = generateNextId(activeCompany.projects, 'PRJ');
    const milestones =
      projectData.status === 'Completed'
        ? DEFAULT_PROJECT_MILESTONES.map((m) => ({ ...m, completed: true }))
        : DEFAULT_PROJECT_MILESTONES.map((m) => ({ ...m, completed: false }));
    const created = {
      ...projectData,
      id: newId,
      milestones,
      progressUpdates: [],
    };

    updateActiveCompany((company) => ({
      ...company,
      projects: [created, ...company.projects],
      customerUpdates: created.customerId
        ? [
            buildCustomerUpdate({
              customerId: created.customerId,
              category: 'Project Update',
              title: `Installation Project ${newId} Created`,
              message: `Your ${created.systemCapacity} kW solar project "${created.name}" is scheduled from ${created.startDate}.`,
            }),
            ...(company.customerUpdates || []),
          ]
        : company.customerUpdates || [],
    }));
    addToast('Project created successfully');
    return newId;
  };

  const toggleProjectMilestone = (projectId, milestoneId) => {
    const project = activeCompany.projects.find((p) => p.id === projectId);
    if (!project) return;

    updateActiveCompany((company) => {
      let updateNote = null;

      const updatedProjects = company.projects.map((p) => {
        if (p.id !== projectId) return p;
        const current = p.milestones || DEFAULT_PROJECT_MILESTONES;
        const target = current.find((m) => m.id === milestoneId);
        const updated = current.map((m) =>
          m.id === milestoneId ? { ...m, completed: !m.completed } : m
        );
        const completedCount = updated.filter((m) => m.completed).length;
        let nextStatus = p.status;
        if (completedCount === updated.length) nextStatus = 'Completed';
        else if (completedCount > 0 && p.status === 'Pending') nextStatus = 'In Progress';

        if (target && !target.completed && p.customerId) {
          const pct = Math.round((completedCount / updated.length) * 100);
          updateNote = buildCustomerUpdate({
            customerId: p.customerId,
            category: 'Project Update',
            title:
              nextStatus === 'Completed'
                ? `Project ${p.id} Completed`
                : `Milestone Completed (${pct}%)`,
            message: `Completed "${target.label}" for ${p.name}. Overall progress is now ${pct}%.`,
          });
        }

        return { ...p, milestones: updated, status: nextStatus };
      });

      return {
        ...company,
        projects: updatedProjects,
        customerUpdates: updateNote
          ? [updateNote, ...(company.customerUpdates || [])]
          : company.customerUpdates || [],
      };
    });
  };

  const addProjectMilestone = (projectId, label) => {
    const clean = (label || '').trim();
    if (!clean) return;

    updateActiveCompany((company) => ({
      ...company,
      projects: company.projects.map((p) => {
        if (p.id !== projectId) return p;
        const current = p.milestones || DEFAULT_PROJECT_MILESTONES;
        const nextMilestone = {
          id: `m-${Date.now()}`,
          label: clean,
          completed: false,
        };
        const nextStatus = p.status === 'Completed' ? 'In Progress' : p.status;
        return {
          ...p,
          milestones: [...current, nextMilestone],
          status: nextStatus,
        };
      }),
    }));
    addToast('Installation milestone added');
  };

  const addProjectProgressUpdate = (projectId, message) => {
    const clean = (message || '').trim();
    if (!clean) return;
    const project = activeCompany.projects.find((p) => p.id === projectId);
    if (!project) return;

    const progressItem = {
      id: `pu-${Date.now()}`,
      message: clean,
      createdAt: new Date().toISOString(),
    };

    updateActiveCompany((company) => ({
      ...company,
      projects: company.projects.map((p) =>
        p.id === projectId
          ? {
              ...p,
              progressUpdates: [progressItem, ...(p.progressUpdates || [])],
            }
          : p
      ),
      customerUpdates: project.customerId
        ? [
            buildCustomerUpdate({
              customerId: project.customerId,
              category: 'Project Update',
              title: `Progress Update — ${project.name}`,
              message: clean,
            }),
            ...(company.customerUpdates || []),
          ]
        : company.customerUpdates || [],
    }));
    addToast('Project progress update posted & customer notified');
  };

  const deleteProject = (projectId) => {
    updateActiveCompany((company) => ({
      ...company,
      projects: company.projects.filter((p) => p.id !== projectId),
    }));
    addToast('Project deleted', 'info');
  };

  // Company Admin Announcement / Custom Update for a Customer
  const publishCustomerAnnouncement = (
    customerId,
    { category = 'Announcement', title, message }
  ) => {
    if (!customerId || !title?.trim() || !message?.trim()) return;
    updateActiveCompany((company) => ({
      ...company,
      customerUpdates: [
        buildCustomerUpdate({
          customerId,
          category,
          title: title.trim(),
          message: message.trim(),
        }),
        ...(company.customerUpdates || []),
      ],
    }));
    addToast('Update published to Customer Portal');
  };

  // =========================================================================
  // PAYMENT MANAGEMENT (Company Admin + Customer Portal + Demo Online Flow)
  // =========================================================================

  const getCompanyPayments = useCallback(
    (companyId = activeCompany.id) => {
      const target = state.companies.find((c) => c.id === companyId);
      if (!target) return [];
      return (target.payments || []).filter((p) => p.companyId === companyId);
    },
    [state.companies, activeCompany.id]
  );

  const getCustomerPayments = useCallback(
    (customerId, companyId = customerAccount?.company.id || activeCompany.id) => {
      const target = state.companies.find((c) => c.id === companyId);
      if (!target || !customerId) return [];
      return (target.payments || []).filter(
        (p) => p.companyId === companyId && p.customerId === customerId
      );
    },
    [state.companies, customerAccount, activeCompany.id]
  );

  const getPaymentSummary = useCallback(
    ({ companyId = activeCompany.id, customerId = null } = {}) => {
      const company = state.companies.find((c) => c.id === companyId);
      if (!company) {
        return {
          totalProjectValue: 0,
          totalQuotationAmount: 0,
          totalReceived: 0,
          totalPaid: 0,
          pendingAmount: 0,
          remainingBalance: 0,
          overdueAmount: 0,
          totalTransactions: 0,
          nextPaymentDue: null,
          paymentStatus: 'Unpaid',
        };
      }

      const payments = (company.payments || []).filter(
        (p) =>
          p.companyId === company.id &&
          (!customerId || p.customerId === customerId)
      );

      const relevantQuotations = (company.quotations || []).filter(
        (q) =>
          (!customerId || q.customerId === customerId) &&
          q.status !== 'Rejected'
      );

      const totalQuotationAmount = relevantQuotations.reduce(
        (sum, q) => sum + (Number(q.totalCost) || 0),
        0
      );
      const totalScheduled = payments.reduce(
        (sum, p) => sum + (Number(p.amount) || 0),
        0
      );
      const totalProjectValue =
        totalQuotationAmount > 0 ? totalQuotationAmount : totalScheduled;

      const totalReceived = payments.reduce(
        (sum, p) => sum + (Number(p.paidAmount) || 0),
        0
      );

      let pendingAmount = 0;
      let overdueAmount = 0;
      let totalTransactions = 0;

      payments.forEach((p) => {
        const effStatus = getEffectivePaymentStatus(p);
        const remainingForItem = Math.max(
          0,
          (Number(p.amount) || 0) - (Number(p.paidAmount) || 0)
        );
        if (effStatus === 'Overdue') {
          overdueAmount += remainingForItem;
          pendingAmount += remainingForItem;
        } else if (effStatus !== 'Paid') {
          pendingAmount += remainingForItem;
        }
        totalTransactions += (p.transactions || []).length;
      });

      const remainingBalance =
        totalProjectValue > 0
          ? Math.max(0, totalProjectValue - totalReceived)
          : pendingAmount;

      const unpaidSorted = payments
        .filter((p) => getEffectivePaymentStatus(p) !== 'Paid')
        .sort((a, b) => String(a.dueDate || '').localeCompare(String(b.dueDate || '')));
      const nextPaymentDue = unpaidSorted[0] || null;

      let paymentStatus = 'Pending';
      if (payments.length === 0 && totalQuotationAmount === 0) {
        paymentStatus = 'Unpaid';
      } else if (overdueAmount > 0) {
        paymentStatus = 'Overdue';
      } else if (remainingBalance === 0 && totalReceived > 0) {
        paymentStatus = 'Paid';
      } else if (totalReceived > 0) {
        paymentStatus = 'Partially Paid';
      }

      return {
        totalProjectValue,
        totalQuotationAmount: totalProjectValue,
        totalReceived,
        totalPaid: totalReceived,
        pendingAmount,
        remainingBalance,
        overdueAmount,
        totalTransactions,
        nextPaymentDue,
        paymentStatus,
      };
    },
    [state.companies, activeCompany.id]
  );

  const createPaymentRequest = (payload) => {
    const quotation = payload.quotationId
      ? activeCompany.quotations.find(
          (q) => q.id === payload.quotationId && q.customerId === payload.customerId
        )
      : null;

    const amount = Number(payload.amount) || 0;
    if (amount <= 0) {
      addToast('Payment amount must be greater than zero', 'error');
      return { ok: false, error: 'Payment amount must be greater than zero.' };
    }

    if (quotation) {
      const existingForQt = (activeCompany.payments || [])
        .filter(
          (p) => p.quotationId === quotation.id && p.status !== 'Rejected'
        )
        .reduce((sum, p) => sum + (Number(p.amount) || 0), 0);
      const remainingQtBalance = Math.max(
        0,
        (Number(quotation.totalCost) || 0) - existingForQt
      );

      if (amount > remainingQtBalance) {
        const msg = `Amount exceeds remaining quotation balance (${remainingQtBalance.toLocaleString('en-IN')} INR).`;
        addToast(msg, 'error');
        return { ok: false, error: msg };
      }
    }

    const newPaymentId = generateNextId(activeCompany.payments || [], 'PAY');
    const dueDate = payload.dueDate || getTodayISO();
    const initialStatus = dueDate < getTodayISO() ? 'Overdue' : 'Pending';

    const newPayment = {
      id: newPaymentId,
      companyId: activeCompany.id,
      customerId: payload.customerId,
      projectId: payload.projectId || '',
      quotationId: payload.quotationId || '',
      description: payload.description.trim(),
      installmentType: payload.installmentType || 'Custom',
      amount,
      paidAmount: 0,
      paymentMode: payload.paymentMode || 'Manual',
      paymentMethod: 'Pending Selection',
      dueDate,
      status: initialStatus,
      instructions:
        (payload.instructions || '').trim() ||
        activeCompany.paymentSettings?.instructions ||
        '',
      transactionRef: '',
      paymentDate: '',
      proofImage: '',
      rejectionReason: '',
      internalNotes: '',
      isDemo: false,
      transactions: [],
    };

    const customerNotifs = [
      buildCustomerUpdate({
        customerId: payload.customerId,
        category: 'Payment Update',
        title: `New Payment Request ${newPaymentId}`,
        message: `${activeCompany.profile.name} requested ₹${amount.toLocaleString('en-IN')} for "${newPayment.description}" (Due: ${dueDate}).`,
      }),
    ];

    if (isDateApproaching(dueDate, 5)) {
      customerNotifs.unshift(
        buildCustomerUpdate({
          customerId: payload.customerId,
          category: 'Payment Reminder',
          title: `Payment Due Soon — ${newPaymentId}`,
          message: `Payment ${newPaymentId} of ₹${amount.toLocaleString('en-IN')} is due on ${dueDate}.`,
        })
      );
    }

    updateActiveCompany((company) => ({
      ...company,
      payments: [newPayment, ...(company.payments || [])],
      customerUpdates: [...customerNotifs, ...(company.customerUpdates || [])],
    }));

    addToast(`Payment request ${newPaymentId} created`);
    return { ok: true, id: newPaymentId };
  };

  const submitManualPayment = (paymentId, submission) => {
    if (!customerAccount) return null;
    const { company, customer } = customerAccount;
    const target = (company.payments || []).find(
      (p) => p.id === paymentId && p.customerId === customer.id
    );
    if (!target) return null;

    const paidAmt = Number(submission.paidAmount) || 0;
    const txnId = generateNextId(
      (company.payments || []).flatMap((p) => p.transactions || []),
      'TXN'
    );

    const txnEntry = {
      id: txnId,
      paymentId: target.id,
      amount: paidAmt,
      paymentDate: submission.paymentDate || getTodayISO(),
      paymentMethod: submission.paymentMethod,
      transactionRef: submission.transactionRef.trim(),
      verificationStatus: 'Verification Pending',
      isDemo: false,
      proofImage: submission.proofImage || '',
      notes: 'Submitted by customer for manual verification',
      createdAt: new Date().toISOString(),
    };

    const adminNotif = {
      id: `pay-sub-${Date.now()}`,
      title: `Payment proof submitted by ${customer.name} for ${target.id} (₹${paidAmt.toLocaleString('en-IN')}) — Verification Pending`,
      time: 'Just now',
      unread: true,
    };

    const customerLog = buildCustomerUpdate({
      customerId: customer.id,
      category: 'Payment Update',
      title: `Payment Proof Submitted (${target.id})`,
      message: `Your ${submission.paymentMethod} payment of ₹${paidAmt.toLocaleString('en-IN')} (Ref: ${submission.transactionRef.trim()}) is awaiting company verification.`,
    });

    setState((prev) => ({
      ...prev,
      companies: prev.companies.map((c) => {
        if (c.id !== company.id) return c;
        return {
          ...c,
          payments: (c.payments || []).map((p) =>
            p.id === paymentId && p.customerId === customer.id
              ? {
                  ...p,
                  status: 'Verification Pending',
                  submittedAmount: paidAmt,
                  paymentMode: 'Manual',
                  paymentMethod: submission.paymentMethod,
                  transactionRef: submission.transactionRef.trim(),
                  paymentDate: submission.paymentDate || getTodayISO(),
                  proofImage: submission.proofImage || p.proofImage || '',
                  rejectionReason: '',
                  transactions: [txnEntry, ...(p.transactions || [])],
                }
              : p
          ),
          notifications: [adminNotif, ...c.notifications],
          customerUpdates: [customerLog, ...(c.customerUpdates || [])],
        };
      }),
    }));

    addToast('Payment proof submitted for verification');
    return txnEntry;
  };

  const verifyPayment = (paymentId, { approvedAmount, internalNotes = '' } = {}) => {
    const payment = (activeCompany.payments || []).find((p) => p.id === paymentId);
    if (!payment) return;

    const remainingRequested = Math.max(
      0,
      (Number(payment.amount) || 0) - (Number(payment.paidAmount) || 0)
    );
    const increment =
      approvedAmount !== undefined && approvedAmount !== ''
        ? Math.min(remainingRequested || Number(payment.amount), Number(approvedAmount) || 0)
        : Number(payment.submittedAmount) || remainingRequested || Number(payment.amount);

    const newPaidAmount = Math.min(
      Number(payment.amount) || 0,
      (Number(payment.paidAmount) || 0) + increment
    );
    const nextStatus =
      newPaidAmount >= (Number(payment.amount) || 0) ? 'Paid' : 'Partially Paid';

    updateActiveCompany((company) => {
      const updatedPayments = (company.payments || []).map((p) => {
        if (p.id !== paymentId) return p;
        let updatedTxns = (p.transactions || []).map((t) =>
          t.verificationStatus === 'Verification Pending'
            ? {
                ...t,
                amount: increment,
                verificationStatus: 'Approved',
                notes: internalNotes.trim() || 'Approved by company admin',
              }
            : t
        );
        if (updatedTxns.length === 0) {
          const txnId = generateNextId(
            (company.payments || []).flatMap((item) => item.transactions || []),
            'TXN'
          );
          updatedTxns = [
            {
              id: txnId,
              paymentId: p.id,
              amount: increment,
              paymentDate: p.paymentDate || getTodayISO(),
              paymentMethod:
                p.paymentMethod && p.paymentMethod !== 'Pending Selection'
                  ? p.paymentMethod
                  : 'Bank Transfer',
              transactionRef: p.transactionRef || `MANUAL-${Date.now().toString().slice(-6)}`,
              verificationStatus: 'Approved',
              isDemo: false,
              notes: internalNotes.trim() || 'Marked approved by admin',
              createdAt: new Date().toISOString(),
            },
          ];
        }

        return {
          ...p,
          paidAmount: newPaidAmount,
          submittedAmount: 0,
          status: nextStatus,
          paymentDate: p.paymentDate || getTodayISO(),
          internalNotes: internalNotes.trim() || p.internalNotes,
          rejectionReason: '',
          transactions: updatedTxns,
        };
      });

      const updates = [
        buildCustomerUpdate({
          customerId: payment.customerId,
          category: 'Payment Approved',
          title: `Payment ${payment.id} Approved — Receipt Ready`,
          message: `${company.profile.name} verified ₹${increment.toLocaleString('en-IN')} for "${payment.description}". Status: ${nextStatus}. Your receipt is now available.`,
        }),
      ];

      return {
        ...company,
        payments: updatedPayments,
        customerUpdates: [...updates, ...(company.customerUpdates || [])],
      };
    });

    addToast(`Payment ${paymentId} approved (${nextStatus})`);
  };

  const rejectPayment = (paymentId, { reason, internalNotes = '' }) => {
    const payment = (activeCompany.payments || []).find((p) => p.id === paymentId);
    if (!payment) return;
    const cleanReason = (reason || '').trim() || 'Payment details could not be verified.';

    updateActiveCompany((company) => ({
      ...company,
      payments: (company.payments || []).map((p) => {
        if (p.id !== paymentId) return p;
        return {
          ...p,
          status: 'Rejected',
          submittedAmount: 0,
          rejectionReason: cleanReason,
          internalNotes: internalNotes.trim() || p.internalNotes,
          transactions: (p.transactions || []).map((t) =>
            t.verificationStatus === 'Verification Pending'
              ? {
                  ...t,
                  verificationStatus: 'Rejected',
                  rejectionReason: cleanReason,
                }
              : t
          ),
        };
      }),
      customerUpdates: [
        buildCustomerUpdate({
          customerId: payment.customerId,
          category: 'Payment Rejected',
          title: `Payment ${payment.id} Verification Rejected`,
          message: `Reason: ${cleanReason}. Please review and resubmit payment proof or pay online.`,
        }),
        ...(company.customerUpdates || []),
      ],
    }));

    addToast(`Payment ${paymentId} rejected`, 'info');
  };

  const updatePaymentDetails = (paymentId, { status, internalNotes }) => {
    const payment = (activeCompany.payments || []).find((p) => p.id === paymentId);
    if (!payment) return;

    updateActiveCompany((company) => {
      const statusChanged = status && status !== payment.status;
      return {
        ...company,
        payments: (company.payments || []).map((p) =>
          p.id === paymentId
            ? {
                ...p,
                status: status || p.status,
                internalNotes:
                  internalNotes !== undefined ? internalNotes : p.internalNotes,
              }
            : p
        ),
        customerUpdates: statusChanged
          ? [
              buildCustomerUpdate({
                customerId: payment.customerId,
                category: 'Payment Update',
                title: `Payment ${payment.id} Status: ${status}`,
                message: `Payment status for "${payment.description}" was updated to ${status}.`,
              }),
              ...(company.customerUpdates || []),
            ]
          : company.customerUpdates || [],
      };
    });
    addToast(`Payment ${paymentId} updated`);
  };

  const sendPaymentDueReminder = (paymentId) => {
    const payment = (activeCompany.payments || []).find((p) => p.id === paymentId);
    if (!payment) return;
    const remaining = Math.max(
      0,
      (Number(payment.amount) || 0) - (Number(payment.paidAmount) || 0)
    );
    updateActiveCompany((company) => ({
      ...company,
      customerUpdates: [
        buildCustomerUpdate({
          customerId: payment.customerId,
          category: 'Payment Reminder',
          title: `Payment Reminder — ${payment.id}`,
          message: `Reminder: ₹${remaining.toLocaleString('en-IN')} for "${payment.description}" is due on ${payment.dueDate}.`,
        }),
        ...(company.customerUpdates || []),
      ],
    }));
    addToast('Payment reminder sent to customer');
  };

  const processDemoPayment = (paymentId, gatewayResult) => {
    if (!customerAccount || !gatewayResult) return null;
    const { company, customer } = customerAccount;
    const target = (company.payments || []).find(
      (p) => p.id === paymentId && p.customerId === customer.id
    );
    if (!target) return null;

    if (!gatewayResult.success) {
      const txnId = generateNextId(
        (company.payments || []).flatMap((p) => p.transactions || []),
        'TXN'
      );
      const failedTxn = {
        id: txnId,
        paymentId: target.id,
        amount: gatewayResult.amount,
        paymentDate: getTodayISO(),
        paymentMethod: gatewayResult.paymentMethod,
        transactionRef: gatewayResult.transactionRef,
        verificationStatus: 'Failed',
        isDemo: true,
        notes: gatewayResult.errorMessage,
        createdAt: gatewayResult.timestamp,
      };
      setState((prev) => ({
        ...prev,
        companies: prev.companies.map((c) => {
          if (c.id !== company.id) return c;
          return {
            ...c,
            payments: (c.payments || []).map((p) =>
              p.id === paymentId
                ? { ...p, transactions: [failedTxn, ...(p.transactions || [])] }
                : p
            ),
          };
        }),
      }));
      addToast('Demo payment simulation failed', 'error');
      return failedTxn;
    }

    const txnId = generateNextId(
      (company.payments || []).flatMap((p) => p.transactions || []),
      'TXN'
    );
    const paidAmt = Number(gatewayResult.amount) || 0;
    const newPaidAmount = Math.min(
      Number(target.amount) || 0,
      (Number(target.paidAmount) || 0) + paidAmt
    );
    const nextStatus =
      newPaidAmount >= (Number(target.amount) || 0) ? 'Paid' : 'Partially Paid';

    const txnEntry = {
      id: txnId,
      paymentId: target.id,
      amount: paidAmt,
      paymentDate: getTodayISO(),
      paymentMethod: gatewayResult.paymentMethod,
      transactionRef: gatewayResult.transactionRef,
      verificationStatus: 'Approved',
      isDemo: true,
      notes: 'Simulated online payment (DEMO)',
      createdAt: gatewayResult.timestamp,
    };

    const adminNotif = {
      id: `demo-pay-${Date.now()}`,
      title: `Demo online payment completed by ${customer.name} for ${target.id} (₹${paidAmt.toLocaleString('en-IN')})`,
      time: 'Just now',
      unread: true,
    };

    const customerNotif = buildCustomerUpdate({
      customerId: customer.id,
      category: 'Receipt Generated',
      title: `Demo Payment Confirmed (${target.id})`,
      message: `Simulated online payment of ₹${paidAmt.toLocaleString('en-IN')} succeeded (Ref: ${gatewayResult.transactionRef}). Receipt ${txnId} generated.`,
    });

    setState((prev) => ({
      ...prev,
      companies: prev.companies.map((c) => {
        if (c.id !== company.id) return c;
        return {
          ...c,
          payments: (c.payments || []).map((p) =>
            p.id === paymentId && p.customerId === customer.id
              ? {
                  ...p,
                  paidAmount: newPaidAmount,
                  status: nextStatus,
                  paymentMode: 'Online',
                  paymentMethod: gatewayResult.paymentMethod,
                  transactionRef: gatewayResult.transactionRef,
                  paymentDate: getTodayISO(),
                  rejectionReason: '',
                  isDemo: true,
                  transactions: [txnEntry, ...(p.transactions || [])],
                }
              : p
          ),
          notifications: [adminNotif, ...c.notifications],
          customerUpdates: [customerNotif, ...(c.customerUpdates || [])],
        };
      }),
    }));

    addToast(`Demo online payment completed (${gatewayResult.transactionRef})`);
    return txnEntry;
  };

  const updateCompanyPaymentSettings = (settingsData) => {
    updateActiveCompany((company) => ({
      ...company,
      paymentSettings: {
        ...(company.paymentSettings || DEFAULT_PAYMENT_SETTINGS),
        ...settingsData,
      },
    }));
    addToast('Company payment & bank settings saved');
  };

  // Employees CRUD
  const saveEmployee = (employeeData) => {
    if (employeeData.id) {
      updateActiveCompany((company) => ({
        ...company,
        employees: company.employees.map((emp) =>
          emp.id === employeeData.id ? { ...emp, ...employeeData } : emp
        ),
      }));
      addToast('Employee updated successfully');
      return employeeData.id;
    }
    const newId = generateNextId(activeCompany.employees, 'EMP');
    const created = { ...employeeData, id: newId };
    updateActiveCompany((company) => ({
      ...company,
      employees: [created, ...company.employees],
    }));
    addToast('Employee added successfully');
    return newId;
  };

  const deleteEmployee = (employeeId) => {
    updateActiveCompany((company) => ({
      ...company,
      employees: company.employees.filter((emp) => emp.id !== employeeId),
    }));
    addToast('Employee removed', 'info');
  };

  // Customer Portal Actions (strictly scoped to customerAccount)
  const respondToQuotation = (quotationId, decision) => {
    if (!customerAccount) return;
    const { company, customer } = customerAccount;
    const targetQt = company.quotations.find(
      (q) => q.id === quotationId && q.customerId === customer.id
    );
    if (!targetQt) return;

    const adminNotif = {
      id: `qt-resp-${Date.now()}`,
      title: `Customer ${customer.name} ${decision.toLowerCase()} quotation ${quotationId}`,
      time: 'Just now',
      unread: true,
    };

    const customerNotif = buildCustomerUpdate({
      customerId: customer.id,
      category: 'Quotation Update',
      title: `Quotation ${quotationId} ${decision}`,
      message: `You marked quotation ${quotationId} as ${decision}. ${company.profile.name} has been notified.`,
    });

    setState((prev) => ({
      ...prev,
      companies: prev.companies.map((c) => {
        if (c.id !== company.id) return c;
        return {
          ...c,
          quotations: c.quotations.map((q) =>
            q.id === quotationId && q.customerId === customer.id
              ? { ...q, status: decision }
              : q
          ),
          notifications: [adminNotif, ...c.notifications],
          customerUpdates: [customerNotif, ...(c.customerUpdates || [])],
        };
      }),
    }));
    addToast(`Quotation ${quotationId} ${decision.toLowerCase()}`);
  };

  const markCustomerUpdateRead = (updateId) => {
    if (!customerAccount) return;
    const { company, customer } = customerAccount;
    setState((prev) => ({
      ...prev,
      companies: prev.companies.map((c) => {
        if (c.id !== company.id) return c;
        return {
          ...c,
          customerUpdates: (c.customerUpdates || []).map((u) =>
            u.id === updateId && u.customerId === customer.id
              ? { ...u, read: true }
              : u
          ),
        };
      }),
    }));
  };

  const markAllCustomerUpdatesRead = () => {
    if (!customerAccount) return;
    const { company, customer } = customerAccount;
    setState((prev) => ({
      ...prev,
      companies: prev.companies.map((c) => {
        if (c.id !== company.id) return c;
        return {
          ...c,
          customerUpdates: (c.customerUpdates || []).map((u) =>
            u.customerId === customer.id ? { ...u, read: true } : u
          ),
        };
      }),
    }));
    addToast('All updates marked as read', 'info');
  };

  const sendCustomerMessageToCompany = ({ subject, message }) => {
    if (!customerAccount) return;
    const { company, customer } = customerAccount;

    const adminNotif = {
      id: `msg-${Date.now()}`,
      title: `Message from ${customer.name} (${customer.id}): ${subject.trim()}`,
      time: 'Just now',
      unread: true,
    };

    const customerLog = buildCustomerUpdate({
      customerId: customer.id,
      category: 'Message Sent',
      title: `Message Sent: ${subject.trim()}`,
      message: message.trim(),
    });

    setState((prev) => ({
      ...prev,
      companies: prev.companies.map((c) => {
        if (c.id !== company.id) return c;
        return {
          ...c,
          notifications: [adminNotif, ...c.notifications],
          customerUpdates: [customerLog, ...(c.customerUpdates || [])],
        };
      }),
    }));
    addToast(`Message sent to ${company.profile.name}`);
  };

  // Settings & Notifications
  const updateCompanyProfile = (profileData) => {
    updateActiveCompany((company) => ({
      ...company,
      profile: { ...company.profile, ...profileData },
    }));
    addToast('Company profile saved');
  };

  const updateUserProfile = (userData) => {
    updateActiveCompany((company) => ({
      ...company,
      user: { ...company.user, ...userData },
    }));
    addToast('User profile updated');
  };

  const markNotificationsRead = () => {
    updateActiveCompany((company) => ({
      ...company,
      notifications: company.notifications.map((n) => ({ ...n, unread: false })),
    }));
  };

  const resetDemoData = () => {
    setState({
      companies: companySession?.company
        ? upsertCompanyList(
            INITIAL_COMPANIES,
            companySession.company,
            companySession.user
          )
        : INITIAL_COMPANIES,
      activeCompanyId: companySession?.company?.id || INITIAL_COMPANIES[0].id,
    });
    addToast('Demo data restored to defaults', 'info');
  };

  const value = {
    companies: state.companies,
    activeCompany,
    activeCompanyId: activeCompany.id,
    isAuthenticated,
    companyAuthLoading,
    companyToken: companySession?.token || '',
    companyUnreadCount,
    setCompanyUnreadCount,
    refreshCompanyUnreadCount,
    syncCompanyWorkspace,
    customerSession: customerSessionAuth,
    customerAuthLoading,
    customerToken: customerSessionAuth?.token || '',
    customerUnreadCount,
    setCustomerUnreadCount,
    refreshCustomerUnreadCount,
    customerAccount,
    toasts,
    addToast,
    dismissToast,
    switchCompany,
    login,
    logout,
    loginCustomerByToken,
    loginCustomerByCredential,
    logoutCustomer,
    registerCompany,
    submitPublicEnquiry,
    createCustomerFromEnquiry,
    saveCustomer,
    deleteCustomer,
    saveEnquiry,
    updateEnquiryStatus,
    updateEnquirySiteVisit,
    deleteEnquiry,
    saveQuotation,
    sendQuotationToCustomer,
    deleteQuotation,
    saveProject,
    toggleProjectMilestone,
    addProjectMilestone,
    addProjectProgressUpdate,
    deleteProject,
    publishCustomerAnnouncement,
    createPaymentRequest,
    submitManualPayment,
    verifyPayment,
    rejectPayment,
    updatePaymentDetails,
    sendPaymentDueReminder,
    processDemoPayment,
    getCustomerPayments,
    getCompanyPayments,
    getPaymentSummary,
    updateCompanyPaymentSettings,
    saveEmployee,
    deleteEmployee,
    respondToQuotation,
    markCustomerUpdateRead,
    markAllCustomerUpdatesRead,
    sendCustomerMessageToCompany,
    updateCompanyProfile,
    updateUserProfile,
    markNotificationsRead,
    resetDemoData,
  };

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}
