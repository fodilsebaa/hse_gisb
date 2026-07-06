# -*- coding: utf-8 -*-

from time import time
from odoo import models, fields, api, _
from odoo.exceptions import Warning, UserError,ValidationError
from datetime import datetime

from logging import warning as w

ETAT_SELECTION_STATE = [
    ('draft','Brouillon'),
    ('valide','Confirmée'),
    ('waiting','En cours'),
    ('done','Traitée'),
    ('canceled','Annulée'),
]
TYPE_SELECTION = [
    ('new','Nouvelle dotation'),
    ('renewed','Renouvellement'),
   
]
USAGE_TYPE_SELECTION = [
    ('clothing','Vêtement de travail'),
    ('ppe','EPI'),
    ('equipment','Informatique'),
    ('office','Bureautique'),
]

class EndowmentForm(models.Model):

    _name = 'endowment.form'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Formulaire de dotation'
    _order = 'name desc'
    
    #if all_done true state skip to done
    
        
    @api.depends('all_done')
    def compute_check(self):
        for rec in self :
            if rec.all_done:
                rec.is_check=True
                rec.write({'state': 'done',})
            else :
                rec.is_check=False
                  
    product_id =fields.Many2one(
        comodel_name='product.product',
        string='Article',
        related='line_ids.product_id'
            )            
    name = fields.Char('Référence', required=True, default='Nouveau', readonly=True, copy=False,)
    employee_id = fields.Many2one(comodel_name='hr.employee', string='Employé', states={'draft': [('readonly', False)]}, readonly=True)
    #serial_number = fields.Char(string='Matricule', related='employee_id.serial_number',readonly=True)
    job_id = fields.Many2one(string='Fonction', related='employee_id.job_id',readonly=True)
    work_location = fields.Char('Lieu de travail', related='employee_id.work_location',)
    gender = fields.Selection(related='employee_id.gender', readonly=True)
    state = fields.Selection(selection=ETAT_SELECTION_STATE, string='État',store=True,  default='draft', readonly=True, tracking=True )
    is_check = fields.Boolean( default=False,compute=compute_check,store=False) 
    line_ids = fields.One2many('endowment.form.line', 'endowment_id', string='Articles à fournir', states={'draft': [('readonly', False)]}, required=True, tracking=True)
    company_id = fields.Many2one(
        comodel_name='res.company',
        string='Société',
        default=lambda self: self.env.company.id, 
        required=True
    )
    picking_ids = fields.Many2many(
        string='Transfére',
        comodel_name='stock.picking'
    )
    is_epi = fields.Boolean(string='Is EPI ?',default=True,store=True) 
    
            
    #is_all_traite True if all line_ids is traite            
    def compute_all_traite(self):
        for record in self:
            if record.line_ids :
                for line in record.line_ids:
                    if not line.traite :
                        record.is_all_traite = False
                        break
                    else :
                        record.is_all_traite = True
            else :
                record.is_all_traite = False
    
    #all_done True if all line_ids is done  
              
    def compute_all_done(self):
        for record in self:
            if record.line_ids :
                for line in record.line_ids:
                    if not line.is_done :
                        record.all_done = False
                        break
                    else :
                        record.all_done = True
            else :
                record.all_done = False
                
    #all_done True if all line_ids is done            
    def compute_all_dispo(self):
        for record in self:
            if record.line_ids :
                for line in record.line_ids:
                
                    if line.qte_dispo <= 0 or line.qte_dispo < line.quantite :
                        record.all_dispo = False
                        break
                    else :
                        record.all_dispo = True
            else :
                record.all_dispo = False
                    
    department_id = fields.Many2one(string='Structure', related='employee_id.department_id',readonly=True)
    date_creation = fields.Datetime('Date', default=lambda self: fields.Datetime.now(), required=True, readonly=True,    )
    type_dotation = fields.Selection(selection=TYPE_SELECTION, string='Type')
    is_all_traite = fields.Boolean(string='All Traité?', default=False,compute=compute_all_traite)     
    all_done = fields.Boolean(string='All transfaire done?', default=False,readonly=False,compute=compute_all_done) 
    all_dispo = fields.Boolean(string='All QTY Disponible?', default=False,readonly=False,compute=compute_all_dispo)       

    def unlink(self):
        for record in self:
            if record.state not in ['canceled','draft']: 
                raise UserError("La suppression est autorisée uniquement à l'état brouillon ou annulé.")
                
        return super(EndowmentForm, self).unlink()
    
         
    #action button confirmer
    def button_validate(self):
        for record in self:
            if record.line_ids:
                for line_product in record.line_ids:
                    if line_product.quantite <= 0:
                        raise UserError('Veuillez saisir la quantité demandée de chaque article.')  
            else :
                raise UserError(' Impossible de créer des transferts. Le tableau des articles est vide.')
            record.write({'state': 'valide',})
            # record.write({'old_state': 'valide',})

    #create sequence
    @api.model
    def create(self, vals):
        request = super(EndowmentForm, self).create(vals)
        dotation_config = self.env['endowment.config'].sudo().search([('company_id','=',self.env.company.name),],limit=1)
        if not dotation_config:
            raise UserError(f"Veillez créer une configuration de dotation pour {self.env.company.name}")
        if self.env.company.id == 8 :
            prefix = 'DD/MGX/%(year)s/'
        else :
            prefix = 'DE/HSE/%(year)s/'
        if request.name == 'Nouveau':
            ot_seq = self.env['ir.sequence'].sudo().search([('prefix','=',prefix),('company_id','=',request.company_id.id)],limit=1)
            if ot_seq:
                request.name = self.env['ir.sequence'].sudo().next_by_code(ot_seq.code) or 'Nouveau'
            else:
                new_ot_seq = self.env['ir.sequence'].sudo().create(
                    {
                        'name': 'Séquence DO pour %s' % request.company_id.name,
                        'code': 'sequence.do.%s' % request.company_id.name.lower().replace(' ', '.'),
                        'implementation': 'standard',
                        'padding': 5,
                        'prefix': prefix,
                        'number_increment': 1,
                        'number_next_actual': 1,
                        'company_id':request.company_id.id,
                        'active':True,
                        'use_date_range': False,
                    }
                )
                if new_ot_seq:
                    request.name = self.env['ir.sequence'].sudo().next_by_code(new_ot_seq.code) or 'Nouveau'
        
        return request
    #Action button annuler
    def button_cancel(self):
        for record in self:
            all_cancel=False
            if record.line_ids :
                for line in record.line_ids:
                    picking = self.env['stock.picking'].sudo().search([('id','=',int(line.id_picking))])
                    if picking :
                        if picking.state == 'cancel':
                            all_cancel = True
                        else :
                            all_cancel = False
                            break
                    else :
                         all_cancel = True
            else :
                all_cancel = True
                    
            if all_cancel :
                record.write({'state': 'canceled'})
            else :
                raise UserError("Impossible d'annuler cette demande de dotation, car des transferts validés ou en cours y sont liés.") 
               
                
            
            # record.write({'old_state': 'canceled'})

    #action button draft
    def button_draft(self):
        for record in self:
            if record.line_ids :
                for line in record.line_ids:
                    line.transfer_name = False
                    line.traite = False
                    line.is_done = False
                    line.id_picking = False
            record.write({'state': 'draft'})
            
            
    
  
        
    #Action button verifier disponibility (update  current 'qty_dispo')            
    def verifier_disponibility(self):
        for rec in self :
            dotation_config = self.env['endowment.config'].sudo().search([('company_id','=',self.company_id.id),],limit=1)
            dotation_lines = rec.line_ids.filtered(lambda product: not product.traite)
            for line in dotation_lines :
                if not dotation_config:
                        raise UserError(f"Veuillez faire la configuration de dotations pour la société {self.env.company.name}")
                quants = self.env['stock.quant'].sudo().search([('product_id','=',line.product_id.id),('location_id','=',line.location_id.id),('company_id','=',self.company_id.id)])
                stock_moves = self.env['stock.move'].sudo().search(
                        [
                            # ('reference','=',record.workorder_id.name),
                            ('product_id','=',line.product_id.id),
                            ('location_id.complete_name','ilike','pc0/stock'),
                            ('company_id','=',self.company_id.id),
                            ('state','!=','done')
                        ]
                    )
                reserved = sum([prod.reserved_availability for prod in stock_moves])
                line.qte_stock = 0
                if quants:
                    for qty in quants:

                        line.qte_stock = line.qte_stock + qty.quantity
                        line.qte_reserve = reserved
                        line.qte_dispo = line.qte_stock - reserved
                        line.location_id = qty.location_id.id

                
               
            
        
        
    #action create transfaire article no traiter
    def make_transfers_for_parts(self):
        for record in self:
            if not record.line_ids:
                raise UserError(' Impossible de créer des transferts. Le tableau des articles est vide.')
            for line_product in record.line_ids:
                if line_product.quantite <= 0:
                    raise UserError('Veuillez saisir la quantité demandée de chaque article.')  
            dotation_config = self.env['endowment.config'].sudo().search([('company_id','=',self.env.company.id),],limit=1)
            if not dotation_config:
                raise UserError(f"Veuillez faire la configuration de dotations pour la société  {record.company_id.name}")
            stock_quants = self.env['stock.quant']
            dotation_lines = record.line_ids.filtered(lambda product: not product.traite and product.qte_dispo > 0 and product.qte_dispo >= product.quantite )    
            if len(dotation_lines) > 0:
                dotation_transfer_ids = [prod.product_id.id for prod in dotation_lines]    
                location_transfer_ids = list(set([prod.location_id.id  for prod in dotation_lines])) 
                picking_type = dotation_config.picking_consom_op_id       
                quants = stock_quants.sudo().search([('product_id', 'in', dotation_transfer_ids),('location_id', 'in', location_transfer_ids),
                                                ('quantity', '>', 0),('company_id','=',self.env.company.id),],) 
                for location in location_transfer_ids:
                    location_parent=self.env['stock.location'].sudo().search([('id','=',location)])
                    stock_pick = self.env['stock.picking'].sudo().create({'origin':record.name,'picking_type_id':picking_type.id,'state':'draft',
                                            'location_id':location_parent.location_id.id,'location_dest_id':picking_type.default_location_dest_id.id,
                                            'department_id':record.department_id.id ,'note':"Dotation de : " + record.employee_id.name})
                    record.picking_ids = [(4, stock_pick.id)]
                    for artcle in dotation_lines:
                        if location ==  artcle.location_id.id :
                            stock_move = self.env['stock.move'].sudo().create({'product_id':artcle.product_id.id,'product_uom_qty':artcle.quantite,
                                            'product_uom':artcle.product_unit.id,'scrapped':True,
                                            'picking_id':stock_pick.id,'name':artcle.product_id.display_name,'location_id':location,'location_dest_id':picking_type.default_location_dest_id.id,
                                        })
                            #update line traite and emplacement  and id transfaire
                            artcle.write({'traite': True,'transfer_name':stock_pick.id,'id_picking':stock_pick.id}) 
                            
                record.state = 'waiting'
                # record.old_state = 'waiting'
                    
                
            else:
                raise UserError('Impossible de créer le(s) transfert(s). Il reste quelques articles non disponibles en stock.')              
                               
class EndowmentFormLine(models.Model):

    _name = 'endowment.form.line'
    _description = 'Ligne de formulaire de dotation'
    _rec_name = 'product_id'


   
    #is_done True if transfaire done all qty (by reliquat)  
    @api.depends('is_done')
    def _compute_state_picking(self):
        for rec in self :
            total=0
            rec.is_done = False
            if rec.id_picking:
                stock_moves = self.env['stock.move'].sudo().search(
                        [
                            # ('reference','=',record.workorder_id.name),
                            ('product_id','=',rec.product_id.id),
                            ('picking_id.origin','=',rec.endowment_id.name),
                            ('state','=','done'),
                            
                        ]
                    )
                if stock_moves :
                    for move in stock_moves :
                        total = total + move.quantity_done
                        
                    if total == rec.quantite:
                        rec.is_done = True
                        rec.transfer_name = stock_moves[-1].picking_id.id
                    else :
                        rec.is_done = False
            else :
                rec.is_done = False
    
    
    
    # def get_category_domain(self):
    #     list_category=[]
    #     categs =self.env['product.category'].sudo().search([('name','=','EP')])
    #     all_categs =self.env['product.category'].sudo().search([])
    #     if self.endowment_id.is_epi:
    #         for r in categs :
    #             list_category.append(r.id)
          
    #     else :
    #         for r in all_categs :
    #             list_category.append(r.id)
          
    #     w(list_category)
    #     return [('categ_id.id','in',list_category)]


   
   
    #get qty disponible et emplacement by product  
    @api.depends('product_id')
    def _compute_reserved_dispo(self):
       
        used_in_ot = 0
        for record in self:
            if record.product_id:
                dotation_config = self.env['endowment.config'].sudo().search([('company_id','=',record.endowment_id.company_id.id),],limit=1)
                if not dotation_config:
                    raise UserError(f"Veillez créer une configuration de dotation pour {self.env.company.name}")
                quants = self.env['stock.quant'].sudo().search([('product_id','=',record.product_id.id),('location_id','=',record.location_id.id),('company_id','=',record.endowment_id.company_id.id)],limit=1)
                stock_moves = self.env['stock.move'].sudo().search(
                    [
                        # ('reference','=',record.workorder_id.name),
                        ('product_id','=',record.product_id.id),
                        ('location_id.complete_name','ilike','pc0/stock'),
                        ('company_id','=',self.endowment_id.company_id.id),
                        ('state','!=','done')
                    ]
                )
                reserved = sum([prod.reserved_availability for prod in stock_moves])
                record.qte_stock = 0
                if quants:
                    for qty in quants:
                        record.qte_stock = record.qte_stock + qty.quantity
                        record.qte_reserve = reserved
                        record.qte_dispo = record.qte_stock - reserved
                        record.location_id = qty.location_id.id
    
                else :
                    record.qte_dispo = 0
                    record.location_id = dotation_config.consom_src_location_ids.ids[0]
                        
    is_done = fields.Boolean(string='transfaire done',compute=_compute_state_picking,default=False)
    traite = fields.Boolean(string='Transfert créé?')
    id_picking = fields.Integer(
        string='id transfére',
    )      
    
    def get_product_by_categ_by_company(self):
        company=self.env['res.company']._company_default_get(),
        config = self.env['endowment.config'].sudo().search([('company_id','=',self.env.company.id),],limit=1)
        return [('categ_id','in',config.categ_ids.ids)]
    
    endowment_id = fields.Many2one(comodel_name='endowment.form', string='Formulaire de dotation', readonly=True,)
    product_id = fields.Many2one('product.product', string="Article " ,readonly=False ,domain=get_product_by_categ_by_company,)

    qte_stock = fields.Float(string='Qte en Stock',compute=_compute_reserved_dispo,store=True,readonly=True)
    qte_reserve = fields.Float(string="Qte réservée",store=True)
    qte_dispo = fields.Float(string="Qte disponible",compute=_compute_reserved_dispo, store=True)
    product_unit = fields.Many2one(string='Unité(s)', related='product_id.uom_id', readonly=True, store=True)
    transfer_name = fields.Many2one('stock.picking', string="Nom du transfert",)
    quantite = fields.Float(string="Qte demandée",default=0.0)
    location_id = fields.Many2one(
        string='Emplacement',
        comodel_name='stock.location',
        domain=lambda self: [('id', 'in', self.env['endowment.config'].sudo().search([('company_id','=',self.env.company.id)]).consom_src_location_ids.ids)]
        
    )
    
    #change qty disponible by emplacement
    @api.onchange('location_id')
    def _check_quantite_by_location(self):
        for record in self:
            if record.location_id:
                quants = self.env['stock.quant'].sudo().search([('product_id','=',record.product_id.id),('location_id','=',record.location_id.id),('company_id','=',self.env.company.id)],limit=1)
                stock_moves = self.env['stock.move'].sudo().search(
                    [
                        # ('reference','=',record.workorder_id.name),
                        ('product_id','=',record.product_id.id),
                        ('location_id.complete_name','ilike','pc0/stock'),
                        ('company_id','=',self.env.company.id),
                        ('state','!=','done')
                    ]
                )
                reserved = sum([prod.reserved_availability for prod in stock_moves])
                if quants:
                    for qty in quants:
                        record.qte_stock = qty.quantity
                        record.qte_reserve = reserved
                        record.qte_dispo = record.qte_stock - reserved
                else :
                    record.qte_dispo = 0
    
    #msg warning if qty demander < 0              
    # @api.onchange('quantite')
    # def _check_quantite(self):
    #     w('check quantity')
    #     for record in self:
    #         if record.quantite and record.quantite > 0:
    #             # w('first')
    #             if record.qte_dispo and record.quantite > record.qte_dispo:
    #                 # w('second')
    #                 raise UserError('Veuillez introduire une quantité correcte.')
    
class EndowmentConfig(models.Model):

    _name = 'endowment.config'
    _description = 'Configuration de la dotation'
    _rec_name = 'company_id'
    # name = fields.Char('Nom',default=lambda self: "Template-" + str(int(datetime.today().timestamp())))
    company_id = fields.Many2one(
        comodel_name='res.company',
        string='Société',
        required=True
    )

    consom_src_location_ids = fields.Many2many(
        string='Emplacements sources de consomation',
        comodel_name='stock.location',
        domain="[('company_id','=',company_id),('usage','=','internal'),]",
    )
   

    # consom_location_id = fields.Many2one(
    #     string='Emplacement de consomation',
    #     comodel_name='stock.location',
    #     domain="[('company_id','=',company_id),('usage','=','inventory'),]",
    # )
    

    picking_consom_op_id = fields.Many2one(
        comodel_name='stock.picking.type',
        string='Opération de consomation',
        domain="""
                [
                    ('company_id','=',company_id),  
           
                ], """
    )
    
    categ_ids= fields.Many2many(
        comodel_name="product.category",
        string="Catégories d'articles",
    )

class Endmoment(models.Model):
    _name='endowment.template.line'
    name=fields.Char("hello")
